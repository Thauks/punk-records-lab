"""One trusted owner, one client and a single short-lived approved answer."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from pydantic import Field, model_validator

from .model import Name, Strict, Time, check, loads, now, screen
from .query import Index, Packet, approve, encode, known_field
from .vault import Denied, Vault

ANSWER_BYTES = 1024
REPEAT_SECONDS = 120
Label = Annotated[str, Field(min_length=1, max_length=160)]


class Prompt(str):
    """Keep existing text callbacks while separating owner actions from data."""

    choices: tuple[str, ...]

    def __new__(cls, text: str, *choices: str):
        prompt = super().__new__(cls, text)
        prompt.choices = choices
        return prompt


Review = Callable[[Prompt], str]


class PickerFull(Denied):
    """The bounded picker cannot guarantee a complete list."""


def preview(text: str) -> str:
    return ascii(text[:160]) + (" [truncated]" if len(text) > 160 else "")


class Recall(Strict):
    subject: Label
    question: Label
    predicate: Name | None = None
    max_bytes: Annotated[int, Field(ge=1, le=ANSWER_BYTES)] = ANSWER_BYTES
    effective: Time | None = None
    known: Time | None = None

    @model_validator(mode="after")
    def validate_scope(self):
        check(bool(self.subject.strip() and self.question.strip()))
        check(self.subject.isprintable() and self.question.isprintable())
        screen(self.subject)
        screen(self.question)
        check(self.predicate or known_field(self.question))
        check((self.effective is None) == (self.known is None))
        return self


@dataclass(frozen=True)
class Approval:
    request: Recall
    packet: Packet
    deadline: float
    repeat: bool


class Session:
    def __init__(
        self,
        vault: Vault,
        destination: str,
        review: Review,
        clock: Callable[[], str] = now,
        timer: Callable[[], float] = time.monotonic,
    ):
        vault.require_review()
        check(destination != "obsidian")
        self.vault, self.destination, self.review = vault, destination, review
        self.clock, self.timer = clock, timer
        self.index = Index(vault.rows, vault.head, vault.revisions, clock)
        self.last: Approval | None = None

    def close(self) -> None:
        self.last = None
        self.index.close()

    def current(self) -> Approval:
        last = self.last
        if not last:
            raise Denied
        with self.vault.locked():
            check(self.timer() < last.deadline)
            record = last.packet.refs[0][1]
            self.index.revalidate(
                self.vault,
                last.packet,
                "#" + record,
                last.request.max_bytes,
                self.destination,
            )
        return last

    def response(self, request: Recall, packet: Packet) -> dict:
        return {
            "destination": self.destination,
            "subject": request.subject,
            "question": request.question,
            "effective": packet.effective,
            "known": packet.known,
            **loads(packet.data),
        }

    def recall(self, request: Recall) -> dict:
        if self.last and self.last.repeat and self.last.request == request:
            try:
                return self.response(request, self.current().packet)
            except ValueError:
                self.last = None
        self.last = None
        v, idx = self.vault, self.index
        v.require_review()
        v.guard(idx.head)
        idx.select(self.destination, request.effective, request.known)
        field = request.predicate or known_field(request.question)
        choices = idx.ranked(request.subject, field, request.question)
        if len(choices) >= idx.PICK_LIMIT:
            raise PickerFull
        if not choices:
            raise Denied
        header = (
            f"Request from {self.destination!a} for {request.subject!a}\n"
            f"{request.question!a} · field {field}"
        )
        sources = [preview(v.rows[v.rows[i].source_id].value) for i, _ in choices]
        labels = [
            f"{source} · {preview(body)}" if sources.count(source) > 1 else source
            for source, (_, body) in zip(sources, choices, strict=True)
        ]
        choice = 1
        if len(choices) > 1:
            options = "\n".join(f"{n}. {label}" for n, label in enumerate(labels, 1))
            choice = int(
                self.review(
                    Prompt(
                        f"{header}\nPrivate sources\n{options}\nSelect one number or cancel",
                        *(str(i) for i in range(1, len(labels) + 1)),
                    )
                )
            )
            check(1 <= choice <= len(choices))
            if labels.count(labels[choice - 1]) != 1:
                raise Denied
        record = choices[choice - 1][0]
        q = "#" + record
        packet = idx.packet(q, request.max_bytes)
        if not packet:
            raise Denied
        result = self.response(request, packet)
        prompt = (
            f"{header}\nPrivate source {labels[choice - 1]}\n"
            f"Answer {result['evidence'][0]['text']!a}\n"
            f"Effective {packet.effective} · known {packet.known}\n"
            "Verify scope. Type once to send, details to inspect, "
            f"repeat for identical requests ({REPEAT_SECONDS}s), or Enter to cancel"
        )
        decision = self.review(Prompt(prompt, "once", "details", "repeat"))
        if decision == "details":
            decision = self.review(
                Prompt(
                    f"{encode(result).decode()}\nType once, repeat or Enter to cancel",
                    "once",
                    "repeat",
                )
            )
        if decision not in ("once", "repeat"):
            raise Denied
        approve(
            v,
            idx,
            packet,
            q,
            request.max_bytes,
            request.effective,
            request.known,
            self.destination,
        )
        self.last = Approval(
            request, packet, self.timer() + REPEAT_SECONDS, decision == "repeat"
        )
        return result

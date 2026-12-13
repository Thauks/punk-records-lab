"""One trusted owner, one client and a single short-lived approved answer."""

import time
from collections.abc import Callable
from typing import Annotated

from pydantic import Field, model_validator

from .model import Name, Strict, Time, check, loads, now, screen
from .query import Index, Packet, approve, encode
from .vault import Denied, Vault

Label = Annotated[str, Field(min_length=1, max_length=160)]
Review = Callable[[str], str]


class Recall(Strict):
    subject: Label
    question: Label
    predicate: Name
    effective: Time | None = None
    known: Time | None = None

    @model_validator(mode="after")
    def validate_scope(self):
        check(bool(self.subject.strip() and self.question.strip()))
        screen(self.subject)
        screen(self.question)
        check((self.effective is None) == (self.known is None))
        return self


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
        self.last: tuple[Recall, Packet, float] | None = None
        self.repeat = False

    def close(self) -> None:
        self.last = None
        self.index.close()

    def current(self) -> Packet:
        """Recheck head, time boundaries and winner before using an old alias."""
        if not self.last:
            raise Denied
        request, packet, deadline = self.last
        v, idx = self.vault, self.index
        with v.locked():
            v.require_review()
            v.guard(packet.head)
            check(self.timer() < deadline)
            idx.select(self.destination, request.effective, request.known)
            view = idx.view
            idx.select(self.destination, packet.effective, packet.known)
            check(view == idx.view)
            alias, record = packet.refs[0]
            fresh = idx.packet("#" + record, 1024, lambda _: alias)
            check(fresh is not None and fresh.data == packet.data)
        return packet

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
        if self.last and self.repeat and self.last[0] == request:
            try:
                return self.response(request, self.current())
            except ValueError:
                self.last = None
        self.last = None
        v, idx = self.vault, self.index
        v.require_review()
        v.guard(idx.head)
        idx.select(self.destination, request.effective, request.known)
        choices = idx.by_predicate(request.predicate)
        if not choices or len(choices) >= 50:
            raise Denied
        scope = request.model_dump_json()
        if len(choices) > 1:
            options = [
                (i + 1, v.rows[row].subject, v.rows[v.rows[row].source_id].value[:160])
                for i, (row, _) in enumerate(choices)
            ]
            choice = int(
                self.review(f"Select one source for {scope!a} or cancel {options!a}")
            )
            check(1 <= choice <= len(choices))
        else:
            choice = 1
        record = choices[choice - 1][0]
        q = "#" + record
        packet = idx.packet(q, 1024)
        if not packet:
            raise Denied
        result = self.response(request, packet)
        row = v.rows[record]
        source = v.rows[row.source_id].value
        decision = self.review(
            f"Private source {source[:500]!a} · {row.subject} · {row.predicate}\n"
            f"Untrusted request. Check team, question and recipient. Release {encode(result).decode()}\n"
            "Type once or repeat (identical request for 120 seconds), otherwise cancel"
        )
        if decision not in ("once", "repeat"):
            raise Denied
        approve(
            v, idx, packet, q, 1024, request.effective, request.known, self.destination
        )
        self.last = (request, packet, self.timer() + 120)
        self.repeat = decision == "repeat"
        return result

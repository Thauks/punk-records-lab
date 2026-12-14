"""An assistant can suggest text. Only the local owner can accept it."""

from collections import Counter
from collections.abc import Callable
from typing import Annotated

from pydantic import Field, model_validator

from .edit import Proposal, correction, permissions
from .model import ID, Name, Strict, Time, check, now, resolve, screen, uid
from .query import ASSISTANT_SOURCE, Index, Policy
from .recall import Label, Prompt, Review, Session, pick_source, preview
from .vault import Denied, Vault


class Memory(Strict):
    subject: Label
    predicate: Name
    text: Annotated[str, Field(min_length=1, max_length=512)]
    effective: Time | None = None
    replaces: ID | None = None

    @model_validator(mode="after")
    def validate_text(self):
        for part in (self.subject, self.predicate, self.text):
            check(part.isprintable() and bool(part.strip()))
            screen(part)
        return self


def propose(session: Session, request: Memory) -> dict[str, str]:
    v = session.vault
    v.require_review()
    v.guard(session.index.head)
    effective = request.effective or session.clock()
    source = ASSISTANT_SOURCE + request.subject
    description = "New independent subject"
    if request.replaces:
        approval = session.current()
        alias, record = approval.packet.refs[0]
        row = v.rows[record]
        check(
            approval.request.subject == request.subject
            and row.predicate == request.predicate
            and alias == request.replaces
            and session.index.policy.grant(row, session.destination).transform
            == "literal"
        )
        proposal = correction(v, record, request.text, effective, source, imported=True)
        description = (
            f"Replace {row.value!a} on {row.subject}. Exclusive end {row.valid_until}"
        )
    else:
        proposal = Proposal(
            v.head,
            uid(),
            request.predicate,
            "fact",
            request.text,
            effective,
            source,
            imported=True,
        )
    decision = session.review(
        Prompt(
            f"Untrusted suggestion from {session.destination!a}. {description}\n"
            f"Subject {request.subject!a} · {request.predicate} · {request.text!a}\n"
            f"Effective {effective}. Type save for private, save-review for a "
            "separate access decision, or Enter to cancel",
            "save",
            "save-review",
        )
    )
    if decision not in ("save", "save-review"):
        raise Denied
    v.require_review()
    stamp = session.clock()
    if request.replaces:
        session.current()
        key = row.subject, row.predicate
        check(resolve(v.rows, stamp, stamp).get(key) == [row])
    saved = proposal.accept(v, lambda: stamp)
    session.last = None
    sharing = "private"
    if decision == "save-review" and allow_request(
        v, saved, session.destination, session.review, session.clock
    ):
        sharing = "eligible_for_review"
    session.index.close()
    session.index = Index(v.rows, v.head, v.revisions, session.clock)
    return {"status": "accepted_locally", "sharing": sharing}


def allow_request(
    v: Vault,
    record: str,
    destination: str,
    review: Review,
    clock: Callable[[], str],
    *,
    current: bool = False,
) -> bool:
    """One private record, one recipient. Sending still needs a release review."""
    base = v.head
    row = v.rows[record]
    source = v.rows[row.source_id]
    try:
        choice = review(
            Prompt(
                f"Allow {destination!a} to request this exact value until revoked, including historical requests?\n"
                f"Source {source.value!a} · {row.predicate} · {row.value!a}\n"
                f"Recorded {row.recorded_at} · Record {row.id}\n"
                "Each new release still needs review. Type allow or leave blank to keep private",
                "allow",
            )
        )
    except Denied:
        choice = ""
    v.require_review()
    v.guard(base)
    if choice != "allow":
        return False
    stamp = clock()
    if current:
        check(resolve(v.rows, stamp, stamp).get((row.subject, row.predicate)) == [row])
    grant = permissions(v, record, [destination], lambda: stamp)
    v.append([grant], base)
    return True


def review_private(
    v: Vault, destination: str, review: Review, clock: Callable[[], str] = now
) -> bool:
    """Owner-only startup picker. Never replace an existing permission decision."""
    v.require_review()
    base = v.head
    stamp = clock()
    latest = Policy(v.rows).latest
    uses = Counter(row.policy_id for row in v.rows.values())
    choices = [
        row
        for group in resolve(v.rows, stamp, stamp).values()
        if len(group) == 1
        for row in group
        if row.kind == "fact"
        and row.policy_id
        and uses[row.policy_id] == 1
        and latest[row.policy_id].id == row.policy_id
        and not latest[row.policy_id].grants
    ]
    if not choices:
        review(
            Prompt(
                "No current private facts with untouched permissions. Start normally or use owner history.",
                "close",
            )
        )
        return False
    choices = sorted(choices, key=lambda row: row.recorded_at, reverse=True)[:10]
    labels = [
        f"{r.predicate} · {preview(r.value)} · {preview(v.rows[r.source_id].value)}"
        for r in choices
    ]
    try:
        choice = pick_source(
            review, "Choose a recent private fact (up to 10). No data is sent.", labels
        )
    except Denied:
        return False
    row = choices[choice]
    v.guard(base)
    return allow_request(v, row.id, destination, review, clock, current=True)

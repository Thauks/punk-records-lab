"""An assistant can suggest text. Only the local owner can accept it."""

from typing import Annotated

from pydantic import Field, model_validator

from .edit import Proposal, correction
from .model import ID, Name, Strict, Time, check, resolve, screen, uid
from .query import Index
from .recall import Label, Session
from .vault import Denied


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
    source = f"Reviewed assistant suggestion for {request.subject}"
    description = "New independent subject"
    if request.replaces:
        packet = session.current()
        alias, record = packet.refs[0]
        row = v.rows[record]
        check(
            session.last
            and session.last[0].subject == request.subject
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
        f"Untrusted suggestion from {session.destination!a}. {description}\n"
        f"Subject {request.subject!a} · {request.predicate} · {request.text!a}\n"
        f"Effective {effective}. Type save to accept locally without sharing, otherwise cancel"
    )
    if decision != "save":
        raise Denied
    v.require_review()
    stamp = session.clock()
    if request.replaces:
        session.current()
        key = row.subject, row.predicate
        check(resolve(v.rows, stamp, stamp).get(key) == [row])
    proposal.accept(v, lambda: stamp)
    session.last = None
    session.index.close()
    session.index = Index(v.rows, v.head, v.revisions, session.clock)
    return {"status": "accepted_locally", "sharing": "private"}

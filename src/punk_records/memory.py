"""An assistant can suggest text. Only the local owner can accept it."""

from typing import Annotated

from pydantic import Field, model_validator

from .edit import Proposal, correction, permissions
from .model import ID, Name, Strict, Time, check, resolve, screen, uid
from .query import Index
from .recall import Label, Prompt, Session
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
    if decision == "save-review":
        base = v.head
        try:
            choice = session.review(
                Prompt(
                    f"Saved privately. Allow {session.destination!a} to request this exact value "
                    f"until revoked, including historical requests?\n"
                    f"{request.subject!a} · {request.predicate} · {request.text!a}\n"
                    "Each new release still needs review. Type allow or leave blank to keep private",
                    "allow",
                )
            )
        except Denied:
            # A timed-out grant prompt cannot undo a committed private save.
            choice = ""
        v.require_review()
        v.guard(base)
        if choice == "allow":
            grant = permissions(v, saved, [session.destination], session.clock)
            v.append([grant], base)
            sharing = "eligible_for_review"
    session.index.close()
    session.index = Index(v.rows, v.head, v.revisions, session.clock)
    return {"status": "accepted_locally", "sharing": sharing}

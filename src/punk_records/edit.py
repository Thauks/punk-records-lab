"""Owner-mediated proposals. Never accept arbitrary policy or identity fields."""

from dataclasses import dataclass

from .model import Grant, Record, check, instant, now, uid
from .vault import Vault


@dataclass(frozen=True)
class Proposal:
    head: str
    subject: str
    predicate: str
    kind: str
    value: str | None
    effective: str
    evidence: str
    parent: str | None = None
    imported: bool = False
    valid_until: str | None = None

    def __post_init__(self):
        start = instant(self.effective)
        if self.valid_until is not None:
            check(start < instant(self.valid_until))

    def accept(self, v: Vault, clock=now) -> str:
        stamp = clock()
        origin = "import" if self.imported else "user"
        source = Record(
            kind="source",
            subject=self.subject,
            predicate="evidence",
            origin=origin,
            captured_at=stamp,
            recorded_at=stamp,
            value=self.evidence,
        )
        row = Record(
            kind=self.kind,
            subject=self.subject,
            predicate=self.predicate,
            value=self.value,
            valid_from=instant(self.effective),
            valid_until=self.valid_until,
            recorded_at=stamp,
            source_id=source.id,
            supersedes=self.parent,
            status="withdrawn" if self.value is None else "confirmed",
            assertion=origin,
            policy_id=uid(),
        )
        deny = Record(
            kind="policy",
            subject=row.policy_id,
            id=row.policy_id,
            predicate="release",
            recorded_at=stamp,
        )
        v.append([source, deny, row], self.head)
        return row.id


def correction(
    v: Vault,
    i: str,
    value: str | None,
    effective: str,
    evidence: str,
    imported: bool = False,
) -> Proposal:
    r = v.rows[i]
    check(r.source_id and r.status != "proposed")
    return Proposal(
        v.head,
        r.subject,
        r.predicate,
        r.kind,
        value,
        effective,
        evidence,
        i,
        imported,
        r.valid_until,
    )


def permissions(v: Vault, i: str, destinations: list[str], clock=now) -> Record:
    r = v.rows[i]
    check(r.policy_id and r.status == "confirmed")
    # CLI-created records have a private policy root. Shared roots need group review.
    check(sum(x.policy_id == r.policy_id for x in v.rows.values()) == 1)
    return Record(
        kind="policy",
        subject=r.policy_id,
        predicate="release",
        recorded_at=clock(),
        grants=tuple(
            Grant(destination=d, field="value", transform="literal")
            for d in destinations
        ),
    )


def reset_grants(v: Vault, clock=now) -> None:
    """Explicit offline recovery. No previously granted value remains eligible."""
    from .query import Policy

    v.require_writer()
    base = v.head
    stamp = clock()
    revocations = [
        Record(kind="policy", subject=p.subject, predicate="release", recorded_at=stamp)
        for p in Policy(v.rows).latest.values()
        if p.grants
    ]
    if revocations:
        base = v.append(revocations, base)
    v.reconcile(base)

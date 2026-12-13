"""Synthetic data only."""

from .model import Grant, Link, Record, instant


def ident(i: int) -> str:
    return f"00000000-0000-4000-8000-{i:012x}"


def at(day: str = "06-05", hour: str = "12:00") -> str:
    return instant(f"2026-{day}T{hour}:00Z")


def policy(i: int, *destinations: str, stamp: str = at("05-01", "07:00")) -> Record:
    return Record(
        id=ident(i),
        subject=ident(90),
        predicate="schedule",
        kind="policy",
        recorded_at=stamp,
        grants=tuple(
            Grant(destination=d, field="value", transform="literal")
            for d in destinations
        ),
    )


def fact(i: int, value: str | None, **kw) -> Record:
    fields = {
        "id": ident(i),
        "subject": ident(90),
        "predicate": "meeting_day",
        "kind": "fact",
        "value": value,
        "source_id": ident(20),
        "valid_from": at("05-01", "00:00"),
        "recorded_at": at("05-01", "08:00"),
    }
    return Record(**(fields | kw))


def sample() -> list[Record]:
    start = at("06-01", "00:00")
    return [
        Record(
            kind="source",
            id=ident(20),
            subject=ident(90),
            predicate="journal",
            value="Mira Vale's synthetic calendar and journal",
            origin="journal",
            captured_at=at("05-01", "06:00"),
            recorded_at=at("05-01", "06:00"),
        ),
        policy(21, "assistant-demo", "obsidian"),
        fact(1, "Tuesday", policy_id=ident(21)),
        fact(
            2,
            "Thursday",
            valid_from=start,
            recorded_at=at("06-04", "09:00"),
            supersedes=ident(1),
            policy_id=ident(21),
        ),
        fact(
            3,
            "Confidential rehearsal",
            predicate="reason",
            links=(Link(relation="explains", target=ident(2)),),
            valid_from=start,
            recorded_at=at("06-04", "09:01"),
        ),
        fact(
            4,
            "Monday",
            assertion="model",
            status="proposed",
            valid_from=start,
            recorded_at=at("06-04", "10:00"),
        ),
        fact(5, "Thursday Thursday", subject=ident(91)),
        fact(6, "North Studio", predicate="employer"),
        fact(
            7,
            "South Studio",
            predicate="employer",
            supersedes=ident(6),
            valid_from=start,
            recorded_at=at(),
        ),
        fact(
            8,
            "Sol",
            predicate="sibling",
            links=(Link(relation="relative", target=ident(5)),),
        ),
        fact(9, "150", predicate="rent", policy_id=ident(22)),
        fact(10, "600", predicate="income"),
        policy(22).model_copy(
            update={
                "grants": (
                    Grant(
                        destination="budget-demo",
                        field="value",
                        transform="ratio",
                        denominator=ident(10),
                    ),
                )
            }
        ),
        fact(11, "Train", predicate="travel"),
        fact(12, "Bicycle", predicate="travel"),
    ]

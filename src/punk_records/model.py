"""Immutable v1 records and two-clock resolution."""

import json
import re
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

ID = Annotated[
    str,
    Field(
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    ),
]
Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]


def uid() -> str:
    return str(uuid4())


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


UTC_PATTERN = r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z$"


def instant(value: str) -> str:
    if not re.fullmatch(UTC_PATTERN, value):
        raise ValueError("UTC required")
    return (
        datetime.fromisoformat(value)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


Time = Annotated[str, Field(pattern=UTC_PATTERN), AfterValidator(instant)]


def check(ok: object) -> None:
    if not ok:
        raise ValueError("invalid data")


def screen(value: str) -> str:
    """Reject recognizable credential material before displaying or accepting it."""
    check(
        not re.search(
            r"AGE-SECRET-KEY-|-----BEGIN .*PRIVATE KEY-----|gh[pousr]_|github_pat_|sk-proj-|AKIA[A-Z0-9]{16}|xox[baprs]-|Bearer [A-Za-z0-9._-]{12,}",
            value,
            re.IGNORECASE,
        )
    )
    value.encode()
    return value


def unique(pairs: list) -> dict:
    obj = dict(pairs)
    check(len(obj) == len(pairs))
    return obj


def loads(data: str | bytes):
    return json.loads(
        data, object_pairs_hook=unique, parse_constant=lambda _: check(False)
    )


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Link(Strict):
    relation: Name
    target: ID


class Grant(Strict):
    destination: Name
    field: Literal["value"]
    transform: Literal["literal", "ratio"]
    denominator: ID | None = None

    @model_validator(mode="after")
    def valid(self):
        check((self.transform == "ratio") == bool(self.denominator))
        return self


def canonical_schema(schema: dict) -> None:
    # Defaults are a creation convenience. Persisted records carry both fields.
    schema["required"] = list(
        dict.fromkeys(["id", "schema_version", *schema["required"]])
    )
    schema["properties"]["schema_version"].pop("default", None)


class Record(Strict):
    model_config = ConfigDict(json_schema_extra=canonical_schema)
    schema_version: Literal[1] = 1
    id: ID = Field(default_factory=uid)
    kind: Literal["fact", "note", "source", "policy"]
    subject: ID
    predicate: Name
    value: Annotated[str, Field(min_length=1, max_length=196608)] | None = None
    valid_from: Time | None = None
    valid_until: Time | None = None
    recorded_at: Time
    source_id: ID | None = None
    assertion: Literal["user", "import", "model"] = "user"
    status: Literal["confirmed", "proposed", "withdrawn"] = "confirmed"
    supersedes: ID | None = None
    links: tuple[Link, ...] = Field(default=(), max_length=64)
    policy_id: ID | None = None
    grants: tuple[Grant, ...] = Field(default=(), max_length=32)
    origin: Name | None = None
    captured_at: Time | None = None

    @model_validator(mode="after")
    def shape(self):
        check(
            not self.valid_until
            or (self.valid_from and self.valid_from < self.valid_until)
        )
        check(self.assertion != "model" or self.status == "proposed")
        check(
            (self.kind == "source") == bool(self.origin)
            and bool(self.origin) == bool(self.captured_at)
        )
        check(not self.grants or self.kind == "policy")
        if self.kind in ("source", "policy"):
            check(
                self.status == "confirmed"
                and not any(
                    (
                        self.source_id,
                        self.policy_id,
                        self.supersedes,
                        self.valid_from,
                        self.links,
                    )
                )
            )
            check(
                self.assertion == "user"
                and ((self.kind == "source") == bool(self.value))
            )
            check(len({g.destination for g in self.grants}) == len(self.grants))
        else:
            check(
                self.source_id
                and ((self.status == "withdrawn") == (self.value is None))
            )
            if self.status == "withdrawn":
                check(self.supersedes)
        if self.value:
            screen(self.value)
        return self

    @classmethod
    def parse(cls, data: str | bytes):
        obj = loads(data)
        check(
            isinstance(obj, dict)
            and "id" in obj
            and type(obj.get("schema_version")) is int
        )
        return cls.model_validate_json(json.dumps(obj, allow_nan=False))


def validate(rows: list[Record]) -> dict[str, Record]:
    by = {r.id: r for r in rows}
    check(len(by) == len(rows))
    policies = {}
    for r in rows:
        if r.kind == "policy":
            check(by[r.subject].kind == "policy" and by[r.subject].subject == r.subject)
            if r.subject in policies:
                check(policies[r.subject] < r.recorded_at)
            else:
                check(r.subject == r.id)
            policies[r.subject] = r.recorded_at
        for link in r.links:
            check(link.target in by)
        if r.kind == "source":
            check(r.captured_at <= r.recorded_at)
        if r.source_id:
            source = by[r.source_id]
            check(source.kind == "source" and source.recorded_at <= r.recorded_at)
        if r.policy_id:
            check(
                by[r.policy_id].kind == "policy"
                and by[r.policy_id].subject == r.policy_id
            )
        for g in r.grants:
            if g.denominator:
                check(by[g.denominator].kind == "fact")
        if r.supersedes:
            p = by[r.supersedes]
            check(
                (r.kind, r.subject, r.predicate) == (p.kind, p.subject, p.predicate)
                and p.recorded_at < r.recorded_at
                and p.status != "proposed"
            )
    return by


def resolve(
    by: dict[str, Record], effective: str, known: str
) -> dict[tuple[str, str], list[Record]]:
    e, k = instant(effective), instant(known)
    active = {
        r.id: r
        for r in by.values()
        if r.source_id
        and r.status != "proposed"
        and r.recorded_at <= k
        and r.valid_from
        and r.valid_from <= e
        and (not r.valid_until or e < r.valid_until)
    }
    hidden = set()
    for r in active.values():
        parent = r.supersedes
        while parent and parent not in hidden:
            hidden.add(parent)
            parent = by[parent].supersedes
    groups = {}
    for r in active.values():
        if r.id not in hidden and r.status != "withdrawn":
            groups.setdefault((r.subject, r.predicate), []).append(r)
    return groups

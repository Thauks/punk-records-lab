"""One disposable projected index per unlocked session."""

import bisect
import json
import re
import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from itertools import islice

from .model import Record, check, instant, now, resolve, uid
from .vault import Vault, atomic, digest, private


def encode(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":")).encode()


def predicate_for(text: str) -> str:
    """Small offline vocabulary. Never drop qualifiers or guess a subject."""
    phrase = " ".join(text.lower().split()).removesuffix("?")
    if phrase in {
        "which weekday",
        "when do we meet",
        "what day do we meet",
        "which day do we meet",
        "what day is our meeting",
    }:
        return "meeting_day"
    return phrase.replace(" ", "_")


class AmbiguousEvidence(Exception):
    """The owner must narrow the approved evidence."""


class Policy:
    def __init__(self, rows: dict[str, Record]):
        self.rows = rows
        self.latest = {}
        for r in rows.values():
            if r.kind == "policy":
                prior = self.latest.get(r.subject)
                if prior:
                    check(prior.recorded_at < r.recorded_at)
                self.latest[r.subject] = r

    def grant(self, r: Record, dest: str):
        p = self.latest.get(r.policy_id)
        if p:
            return next((g for g in p.grants if g.destination == dest), None)

    def project(self, r: Record, dest: str, winners: set[str]) -> str | None:
        grant = self.grant(r, dest)
        if not grant:
            return None
        if grant.transform == "literal":
            return r.value
        if grant.denominator not in winners or r.kind != "fact":
            return None
        other = self.rows[grant.denominator]
        if other.subject != r.subject or other.id == r.id:
            return None
        if not all(
            re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,4})?", x)
            for x in (r.value, other.value)
        ):
            return None
        if Decimal(other.value):
            return f"{Decimal(r.value) / Decimal(other.value):.4f}"


@dataclass(frozen=True)
class Packet:
    destination: str
    head: str
    data: bytes
    refs: tuple[tuple[str, str], ...]
    effective: str
    known: str
    requested: tuple[str | None, str | None]


class Index:
    def __init__(
        self, rows: dict[str, Record], head: str, revisions: dict[str, str], clock=now
    ):
        self.rows, self.head, self.clock = rows, head, clock
        self.policy = Policy(rows)
        self.boundaries = sorted(
            {
                t
                for r in rows.values()
                for t in (r.valid_from, r.valid_until, r.recorded_at)
                if t
            }
        )
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
        PRAGMA temp_store=MEMORY;
        CREATE TABLE records(id TEXT PRIMARY KEY,subject,predicate,recorded,source,policy,parent,revision);
        CREATE INDEX by_predicate ON records(predicate,subject);
        CREATE INDEX history ON records(subject,predicate,recorded);
        CREATE INDEX lineage ON records(parent);
        CREATE TABLE visible(id TEXT PRIMARY KEY,body TEXT);
        CREATE VIRTUAL TABLE terms USING fts5(body);
        """)
        self.db.executemany(
            "INSERT INTO records VALUES(?,?,?,?,?,?,?,?)",
            (
                (
                    r.id,
                    r.subject,
                    r.predicate,
                    r.recorded_at,
                    r.source_id,
                    r.policy_id,
                    r.supersedes,
                    revisions[r.id],
                )
                for r in rows.values()
            ),
        )
        self.view = None

    def close(self) -> None:
        self.db.close()
        self.rows = {}
        self.policy = None

    def select(self, dest: str, e: str | None = None, k: str | None = None) -> None:
        self.requested = (e, k)
        stamp = self.clock()
        e, k = instant(e or stamp), instant(k or stamp)
        self.effective, self.known = e, k
        key = (
            dest,
            bisect.bisect(self.boundaries, e),
            bisect.bisect(self.boundaries, k),
        )
        if key == self.view:
            return
        self.view = None
        self.db.executescript("DELETE FROM visible;DELETE FROM terms;")
        groups = resolve(self.rows, e, k)
        self.conflicts = [key for key, group in groups.items() if len(group) > 1]
        winners = {group[0].id for group in groups.values() if len(group) == 1}
        self.db.executemany(
            "INSERT INTO visible VALUES(?,?)",
            (
                (i, body)
                for i in sorted(winners)
                if (body := self.policy.project(self.rows[i], dest, winners))
                is not None
            ),
        )
        self.db.execute("INSERT INTO terms(rowid,body) SELECT rowid,body FROM visible")
        self.view = key

    def by_predicate(self, text: str) -> list[tuple[str, str]]:
        """Local picker over the current eligible view. Never export labels."""
        check(self.view and len(text) <= 512)
        key = "_".join(text.strip().lower().split())
        return self.db.execute(
            "SELECT v.id,v.body FROM records r JOIN visible v ON r.id=v.id WHERE r.predicate=? ORDER BY r.subject,v.id LIMIT 50",
            (key,),
        ).fetchall()

    def search(self, q: str) -> list[tuple[str, str]]:
        return list(islice(self.candidates(q, require_unique=False), 50))

    def predicate_hits(self, text: str, require_unique: bool):
        hits = self.by_predicate(text)
        if require_unique and len(hits) > 1:
            raise AmbiguousEvidence
        return hits

    def candidates(self, q: str, *, require_unique: bool = True):
        """Stream one stable ranking in pages with bounded application work."""
        check(self.view and len(q) <= 512)
        if q.startswith("#"):
            return self.db.execute(
                "SELECT * FROM visible WHERE id=?", (q[1:],)
            ).fetchall()
        if q.startswith("@"):
            return self.predicate_hits(q[1:], require_unique)
        terms = re.findall(r"\w+", q)
        if not terms or len(terms) > 16:
            return []
        match = " AND ".join('"' + word + '"' for word in terms)
        cursor = self.db.execute(
            """SELECT v.id,v.body FROM terms JOIN visible v ON v.rowid=terms.rowid
        WHERE terms MATCH ? ORDER BY bm25(terms),v.id LIMIT 251""",
            (match,),
        )
        first = cursor.fetchmany(50)
        if not first:
            return self.predicate_hits(predicate_for(q), require_unique)
        return self.pages(first, cursor)

    @staticmethod
    def pages(page, cursor):
        while page:
            yield from page
            page = cursor.fetchmany(50)

    def packet(self, q: str, budget: int = 512, alias=None) -> Packet | None:
        check(0 < budget <= 65536)
        claims = []
        refs = []
        seen: set[str] = set()
        bodies: set[str] = set()
        self.scan_limited = False
        for pos, (i, body) in enumerate(self.candidates(q)):
            if pos == 250:
                self.scan_limited = True
                break
            if len(body) > budget:
                continue
            if i in seen:
                continue
            seen.add(i)
            if body in bodies:
                raise AmbiguousEvidence
            cite = alias(i) if alias else uid()
            candidate = [*claims, {"text": body, "cite": cite}]
            if len(encode({"evidence": candidate})) <= budget:
                bodies.add(body)
                claims = candidate
                refs.append((cite, i))
        if not refs:
            return None
        return Packet(
            self.view[0],
            self.head,
            encode({"evidence": claims}),
            tuple(refs),
            self.effective,
            self.known,
            self.requested,
        )


def approve(
    v: Vault,
    index: Index,
    preview: Packet,
    q: str,
    budget: int,
    e: str | None,
    k: str | None,
    destination: str,
) -> bytes:
    v.require_review()
    with v.locked():
        v.guard(preview.head)
        check(preview.destination == destination and destination != "obsidian")
        check((e, k) == preview.requested and index.head == preview.head)
        index.select(destination, e, k)
        # Re-evaluate current defaults, preserving the original preview instants.
        check(
            index.view[1:]
            == (
                bisect.bisect(index.boundaries, preview.effective),
                bisect.bisect(index.boundaries, preview.known),
            )
        )
        index.effective, index.known = preview.effective, preview.known
        # Rebuild using the preview aliases, including when earlier hits were oversized.
        mapping = {i: cite for cite, i in preview.refs}
        check(all(re.fullmatch("[0-9a-f-]{36}", a) for a, _ in preview.refs))
        check(index.packet(q, budget, lambda i: mapping.get(i, uid())) == preview)
        check(len({a for a, _ in preview.refs}) == len(preview.refs))
        for alias, i in preview.refs:
            check(not (v.state / (alias + ".age")).exists())
            r = v.rows[i]
            grant = index.policy.grant(r, destination)
            ids = [i] + ([grant.denominator] if grant.denominator else [])
            evidence = [[j, v.rows[j].source_id, v.revisions[j]] for j in ids]
            receipt = [
                v.vault,
                preview.head,
                destination,
                index.policy.latest[r.policy_id].id,
                {
                    "version": 2,
                    "effective": preview.effective,
                    "known": preview.known,
                    "packet_sha256": digest(preview.data),
                    "alias": alias,
                },
                evidence,
            ]
            atomic(v.state / (alias + ".age"), v.encrypt(encode(receipt)))
        return preview.data


def trace(v: Vault, alias: str):
    check(re.fullmatch("[0-9a-f-]{36}", alias))
    receipt = json.loads(v.decrypt(private(v.state / (alias + ".age")).read_bytes()))
    check(receipt[0] == v.vault)
    if len(receipt) == 5:
        receipt.insert(4, {"version": 1, "effective": None, "known": None})
    else:
        check(
            len(receipt) == 6
            and receipt[4]["version"] == 2
            and receipt[4]["alias"] == alias
        )
    for i, source, rev in receipt[-1]:
        check(v.revisions[i] == rev and v.rows[i].source_id == source)
    return receipt

"""One disposable projected index per unlocked session."""

import bisect
import json
import re
import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from itertools import chain, islice

from .model import Record, check, instant, now, resolve, uid
from .vault import Vault, atomic, digest, private


def encode(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":")).encode()


# The v1 proposal writer uses this fixed provenance string, never a free-text
# source search. A label helps route a request but cannot authorize disclosure.
ASSISTANT_SOURCE = "Reviewed assistant suggestion for "
PHRASES = {
    "meeting_day": (
        "which weekday",
        "when do we meet",
        "what day do we meet",
        "which day do we meet",
        "what day is our meeting",
        "which day is our weekly sync",
        "what weekday is the team gathering",
        "what day is standup",
    ),
    "project_status": (
        "where did we leave off",
        "what is the project status",
        "what's the latest status",
    ),
    "database_choice": (
        "which database did we choose",
        "which db did we pick",
        "what is our storage engine",
    ),
}
# Optional lexical hints reorder candidates only within the requested field.
SYNONYMS = (
    ("database", "db", "dbms"),
    ("format", "filetype"),
    ("deadline", "due"),
    ("launch", "ship", "release"),
)


def known_field(text: str) -> str | None:
    phrase = " ".join(text.casefold().split()).removesuffix("?")
    return next((key for key, variants in PHRASES.items() if phrase in variants), None)


def predicate_for(text: str) -> str:
    return known_field(text) or "_".join(text.lower().split()).removesuffix("?")


def label_key(label: str) -> str:
    return digest(" ".join(label.casefold().split()).encode())


def rank_terms(question: str) -> str:
    words = set(re.findall(r"\w+", question.casefold()))
    for aliases in SYNONYMS:
        if not words.isdisjoint(aliases):
            words.update(aliases)
    return " OR ".join(f'"{word}"' for word in sorted(words))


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
    PICK_LIMIT = 50

    def __init__(
        self, rows: dict[str, Record], head: str, revisions: dict[str, str], clock=now
    ):
        check(rows.keys() <= revisions.keys())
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
        CREATE TABLE visible(id TEXT PRIMARY KEY,body TEXT,predicate TEXT,subject TEXT,label TEXT);
        CREATE INDEX by_label ON visible(predicate,label,subject,id);
        CREATE INDEX by_predicate ON visible(predicate,subject,id);
        CREATE VIRTUAL TABLE terms USING fts5(body);
        """)
        self.view = None

    def close(self) -> None:
        self.db.close()
        self.rows = {}
        self.policy = None

    def _view_key(self, dest: str, effective: str, known: str) -> tuple[str, int, int]:
        return (
            dest,
            bisect.bisect(self.boundaries, effective),
            bisect.bisect(self.boundaries, known),
        )

    def select(self, dest: str, e: str | None = None, k: str | None = None) -> None:
        # A failed switch must not leave the previous view usable.
        previous, self.view = self.view, None
        stamp = self.clock()
        self.effective, self.known = instant(e or stamp), instant(k or stamp)
        self.requested = (e, k)
        key = self._view_key(dest, self.effective, self.known)
        if key != previous:
            self._project(dest)
        self.view = key

    def _project(self, dest: str) -> None:
        self.db.executescript("DELETE FROM visible;DELETE FROM terms;")
        groups = resolve(self.rows, self.effective, self.known)
        self.conflicts = [key for key, group in groups.items() if len(group) > 1]
        winners = {group[0].id for group in groups.values() if len(group) == 1}
        self.db.executemany(
            "INSERT INTO visible VALUES(?,?,?,?,?)",
            (
                (i, body, self.rows[i].predicate, self.rows[i].subject, self._label(i))
                for i in sorted(winners)
                if (body := self.policy.project(self.rows[i], dest, winners))
                is not None
            ),
        )
        self.db.execute("INSERT INTO terms(rowid,body) SELECT rowid,body FROM visible")

    def _label(self, i: str) -> str:
        row = self.rows[i]
        if row.assertion == "import":
            src = self.rows[row.source_id]
            if src.origin == "import" and src.value.startswith(ASSISTANT_SOURCE):
                return label_key(src.value.removeprefix(ASSISTANT_SOURCE))
        return ""

    def ranked(self, subject: str, field: str, question: str) -> list[tuple[str, str]]:
        """Route only eligible facts. Unlabelled sources still need owner review."""
        check(self.view and len(question) <= 160)
        rows = self.db.execute(
            """SELECT rowid,id,body,label FROM visible
               WHERE predicate=? AND label IN ('',?)
               ORDER BY label DESC,subject,id LIMIT ?""",
            (field, label_key(subject), self.PICK_LIMIT),
        ).fetchall()
        match = rank_terms(question)
        if 1 < len(rows) < self.PICK_LIMIT and match:
            ids = [r[0] for r in rows]
            marks = ",".join("?" for _ in ids)
            scores = dict(
                self.db.execute(
                    f"SELECT rowid,bm25(terms) FROM terms WHERE terms MATCH ? AND rowid IN ({marks})",
                    (match, *ids),
                )
            )
            rows.sort(key=lambda row: (not row[3], scores.get(row[0], 0)))
        return [(i, body) for _, i, body, _ in rows]

    def by_predicate(self, text: str) -> list[tuple[str, str]]:
        """Local picker over the current eligible view. Never export labels."""
        check(self.view and len(text) <= 512)
        key = "_".join(text.strip().lower().split())
        return self.db.execute(
            "SELECT id,body FROM visible WHERE predicate=? ORDER BY subject,id LIMIT ?",
            (key, self.PICK_LIMIT),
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
                "SELECT id,body FROM visible WHERE id=?", (q[1:],)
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
        first = cursor.fetchone()
        if first is None:
            return self.predicate_hits(predicate_for(q), require_unique)
        return chain((first,), cursor)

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

    def revalidate(
        self, v: Vault, preview: Packet, q: str, budget: int, destination: str
    ) -> None:
        """Under the owner lock, rebuild exactly the packet approved for this scope."""
        v.require_review()
        v.guard(preview.head)
        check(self.head == preview.head)
        check(preview.destination == destination and destination != "obsidian")
        self.select(destination, *preview.requested)
        check(
            self.view == self._view_key(destination, preview.effective, preview.known)
        )
        self.effective, self.known = preview.effective, preview.known
        aliases = {i: cite for cite, i in preview.refs}
        check(all(re.fullmatch("[0-9a-f-]{36}", a) for a in aliases.values()))
        check(len(set(aliases.values())) == len(preview.refs))
        check(self.packet(q, budget, lambda i: aliases.get(i) or uid()) == preview)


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
    with v.locked():
        check((e, k) == preview.requested)
        index.revalidate(v, preview, q, budget, destination)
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

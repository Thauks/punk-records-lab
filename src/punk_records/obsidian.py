"""A deliberately narrow Markdown interchange format with flat YAML strings."""

import re
from pathlib import Path

from .edit import Proposal, correction
from .model import check, loads, screen, uid
from .query import Policy, encode
from .vault import Conflict, Vault, atomic, digest, private, safe, separate

MAX = 256 * 1024


def plain(value: str) -> None:
    screen(value)
    check(0 < len(value.encode()) <= MAX - 512)
    check(
        not re.search(
            r"(?i)\[|\]|<|>|!\s*\(|[a-z][a-z0-9+.-]*:/{1,2}|www\.|\x00|\r|\x1b", value
        )
    )


def render(alias: str, body: str, previous: str | None) -> bytes:
    plain(body)
    link = f"\n\nPrevious [[{previous}]]" if previous else ""
    return f'---\nid: "{alias}"\n---\n{body}{link}\n'.encode()


class Workspace:
    def __init__(self, v: Vault, path: Path):
        v.require_review()
        self.v = v
        self.root = safe(path)
        separate(self.root, v.path, v.state)
        self.records = safe(self.root / "Records")
        self.inbox = safe(self.root / "Inbox")
        self.file = safe(v.state / ("view-" + digest(str(self.root).encode()) + ".age"))
        self.head, self.notes, self.done = v.head, {}, []
        if self.file.exists():
            vault, self.head, self.notes, self.done = loads(
                v.decrypt(private(self.file).read_bytes())
            )
            check(vault == v.vault)
        else:
            check(not self.root.exists() or not any(self.root.iterdir()))
        for p in [self.root, self.records, self.inbox]:
            p.mkdir(mode=0o700, exist_ok=True)

    def save(self) -> None:
        for entry in self.notes.values():
            if len(entry) == 3:
                entry.append(self.head)
        data = encode([self.v.vault, self.v.head, self.notes, self.done])
        atomic(self.file, self.v.encrypt(data))
        self.head = self.v.head

    def scan(self):
        found = {}
        drafts = {}
        for folder in (self.records, self.inbox):
            for path in safe(folder).iterdir():
                check(
                    safe(path).is_file()
                    and path.stat().st_nlink == 1
                    and path.suffix == ".md"
                    and path.stat().st_size <= MAX
                )
                data = path.read_bytes()
                text = data.decode()
                if folder == self.inbox:
                    plain(text)
                    check(not text.startswith("---"))
                    drafts[path.name] = (path, text)
                    continue
                match = re.fullmatch(
                    r'---\nid: "([0-9a-f-]{36})"\n---\n(.*)\n', text, re.DOTALL
                )
                check(match)
                alias, body = match.groups()
                check(alias in self.notes and alias not in found)
                _i, prev, old = self.notes[alias][:3]
                if prev:
                    suffix = f"\n\nPrevious [[{prev}]]"
                    check(body.endswith(suffix))
                    body = body[: -len(suffix)]
                plain(body)
                found[alias] = (path, body, digest(data) != old)
        return found, drafts

    def plan(self):
        found, _ = self.scan()
        if any(dirty for _, _, dirty in found.values()):
            raise Conflict
        aliases = {entry[0]: a for a, entry in self.notes.items()}
        policy = Policy(self.v.rows)
        for r in self.v.rows.values():
            g = policy.grant(r, "obsidian")
            if (
                g
                and g.transform == "literal"
                and r.status == "confirmed"
                and r.source_id
            ):
                aliases.setdefault(r.id, uid())
        plan = {}
        for i, a in aliases.items():
            if a in self.notes:
                continue
            r = self.v.rows[i]
            prev = aliases.get(r.supersedes)
            if prev in self.notes and (
                prev not in found or found[prev][0].stem != prev
            ):
                prev = None
            plan[a] = (i, prev, render(a, r.value, prev))
        return plan

    def export(self, plan: dict) -> None:
        with self.v.locked():
            self.v.require_review()
            self.v.guard(self.v.head)
            found, _ = self.scan()
            if any(dirty for _, _, dirty in found.values()):
                raise Conflict
            policy = Policy(self.v.rows)
            for a, (i, prev, data) in plan.items():
                r = self.v.rows[i]
                grant = policy.grant(r, "obsidian")
                check(
                    grant
                    and grant.transform == "literal"
                    and r.status == "confirmed"
                    and r.source_id
                )
                check(
                    re.fullmatch("[a-f0-9-]{36}", a)
                    and (not prev or prev in self.notes or prev in plan)
                )
                check(data == render(a, r.value, prev))
                with safe(self.records / (a + ".md")).open("xb") as f:
                    f.write(data)
                self.notes[a] = [i, prev, digest(data), self.v.head]
            self.save()

    def check_base(self, alias: str) -> None:
        entry = self.notes[alias]
        base = entry[3] if len(entry) > 3 else self.head
        if base == self.v.head:
            return
        check(re.fullmatch("[0-9a-f]{40}", base))
        chain = self.v.git("rev-list", self.v.head).decode().splitlines()
        if base not in chain:
            raise Conflict
        newer = set(chain[: chain.index(base)])
        original = self.v.rows[entry[0]]
        for row in self.v.rows.values():
            if self.v.revisions[row.id] not in newer:
                continue
            if (row.subject, row.predicate) == (
                original.subject,
                original.predicate,
            ) or (row.kind == "policy" and row.subject == original.policy_id):
                raise Conflict

    def pending(self, drafts: dict) -> dict:
        # Legacy digests lack file identity. Require explicit reconciliation.
        legacy = {d for d in self.done if isinstance(d, str)}
        known = {d[1]: d for d in self.done if isinstance(d, list)}
        missing = [d for name, d in known.items() if name not in drafts]
        result = {}
        renames: dict[str, str] = {}
        for name, (path, text) in sorted(drafts.items()):
            content = digest(text.encode())
            previous = known.get(name)
            if previous is None:
                matches = [d for d in missing if d[2] == content]
                if matches:
                    new_names = [
                        n
                        for n, (_, body) in drafts.items()
                        if n not in known and digest(body.encode()) == content
                    ]
                    if len(matches) != 1 or len(new_names) != 1:
                        raise Conflict
                    previous = matches[0]
                    renames[previous[0]] = name
            if content in legacy:
                raise Conflict
            if previous and previous[2] == content:
                continue
            # Pending handles are stable across repeated scans of the same proposal.
            key = digest(encode([name, content]))
            result[key] = (path, text)
        if renames:
            self.persist_renames(renames)
        return result

    def persist_renames(self, renames: dict[str, str]) -> None:
        """Update only the encrypted Inbox mapping after a complete, unambiguous scan."""
        with self.v.locked():
            self.v.require_review()
            self.v.guard(self.v.head)
            baseline = loads(self.v.decrypt(private(self.file).read_bytes()))
            if baseline != [self.v.vault, self.head, self.notes, self.done]:
                raise Conflict
            for entry in baseline[3]:
                if isinstance(entry, list) and entry[0] in renames:
                    entry[1] = renames[entry[0]]
            atomic(self.file, self.v.encrypt(encode(baseline)))
            self.done = baseline[3]

    def review(self):
        found, inbox = self.scan()
        changes = {a: (p, b) for a, (p, b, dirty) in found.items() if dirty}
        for alias in changes:
            self.check_base(alias)
        return changes | self.pending(inbox)

    def proposal(self, a: str, effective: str) -> Proposal:
        _path, body = self.review()[a]
        if a in self.notes:
            i = self.notes[a][0]
            if self.v.rows[i].kind == "fact":
                check("\n" not in body and body == body.strip())
            return correction(
                self.v, i, body, effective, "Reviewed Markdown edit", True
            )
        return Proposal(
            self.v.head,
            uid(),
            "inbox",
            "note",
            body,
            effective,
            "Reviewed Inbox",
            imported=True,
        )

    def accept(self, a: str, p: Proposal, clock) -> str:
        changes = self.review()
        path, body = changes[a]
        check(body == p.value and p.imported and p.head == self.v.head)
        if a in self.notes:
            i, prev, _ = self.notes[a][:3]
            check(p.parent == i)
            original = render(a, self.v.rows[i].value, prev)
            check(path.read_bytes() == render(a, body, prev))
        else:
            check(not p.parent and p.kind == "note")
        new = p.accept(self.v, clock)
        if a in self.notes:
            if path.read_bytes() != render(a, body, prev):
                raise Conflict
            atomic(path, original)
        else:
            existing = next(
                (d for d in self.done if isinstance(d, list) and d[1] == path.name),
                None,
            )
            if existing:
                existing[2] = digest(body.encode())
            else:
                self.done.append([uid(), path.name, digest(body.encode())])
        self.save()
        return new

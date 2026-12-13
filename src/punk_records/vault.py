"""Single-writer bare vault. Only verified Git objects enter the decoder."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .model import Record, check, loads, uid, validate

LIMIT = 1 << 20
MAIN = "refs/heads/main"
ZERO = "0" * 40


class Integrity(Exception):
    pass


class Conflict(Exception):
    pass


class Denied(Exception):
    pass


def run(*args, data: bytes = b"", cwd: Path | None = None) -> bytes:
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "file:ssh:https",
        "LC_ALL": "C",
    }
    p = subprocess.run(
        args,
        input=data,
        capture_output=True,
        check=False,
        cwd=cwd,
        env=env,
        timeout=120,
    )
    if p.returncode:
        raise Integrity("external operation failed")
    return p.stdout


def safe(path: Path) -> Path:
    path = path.absolute()
    check(path.resolve() == path and not path.is_symlink())
    return path


def separate(*paths: Path) -> None:
    for i, p in enumerate(paths):
        safe(p)
        for parent in p.parents:
            check(parent.name != ".git" and not (parent / ".git").exists())
            check(not ((parent / "HEAD").exists() and (parent / "objects").exists()))
        for other in paths[:i]:
            check(not p.is_relative_to(other) and not other.is_relative_to(p))


def private(path: Path) -> Path:
    safe(path)
    check(path.stat().st_mode & 0o077 == 0 and path.stat().st_uid == os.getuid())
    return path


def atomic(path: Path, data: bytes) -> None:
    safe(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def batches(rows: list[Record]):
    buf = []
    size = 512
    for row in rows:
        line = row.model_dump_json().encode() + b"\n"
        check(len(line) <= LIMIT - 512)
        if size + len(line) > LIMIT or len(buf) == 256:
            yield b"".join(buf)
            buf = []
            size = 512
        buf.append(line)
        size += len(line)
    if buf:
        yield b"".join(buf)


def git_init(path: Path) -> None:
    separate(path)
    path.mkdir(mode=0o700)
    run("git", "init", "--bare", "--template=", "--initial-branch=main", path)


def key_file(path: Path) -> Path:
    check(private(path).is_file())
    return path


def public_signer(path: Path) -> bytes:
    # Drop comments supplied by the custodian. Only Ed25519 is supported.
    kind, key, *_ = run("ssh-keygen", "-y", "-P", "", "-f", key_file(path)).split()
    check(kind == b"ssh-ed25519")
    return kind + b" " + key


def public_recipient(path: Path) -> str:
    recipient = run("age-keygen", "-y", key_file(path)).decode().strip()
    check(re.fullmatch(r"age1[a-z0-9]{58}", recipient))
    return recipient


def locations(path: Path, state: Path, keys: Path | None) -> tuple[Path, ...]:
    """Disjoint vault and owner paths, with the key directory always last."""
    paths = (safe(path), safe(state))
    if keys is not None:
        keys = private(safe(keys))
        check(keys.is_dir())
        paths += (keys,)
    separate(*paths)
    return paths


class Vault:
    @classmethod
    def create(cls, path: Path, state: Path, *, keys: Path | None = None):
        paths = locations(path, state, keys)
        path, state = paths[:2]
        check(not path.exists() and not state.exists())
        if keys is None:
            state.mkdir(mode=0o700)
            run("age-keygen", "-pq=false", "-o", state / "identity")
            run(
                "ssh-keygen",
                "-q",
                "-t",
                "ed25519",
                "-N",
                "",
                "-C",
                "owner",
                "-f",
                state / "sign",
            )
        root = paths[-1]
        recipient = public_recipient(root / "identity")
        signer = public_signer(root / "sign")
        if keys is not None:
            state.mkdir(mode=0o700)
        allowed = b"owner " + signer + b"\n"
        atomic(state / "allowed", allowed)
        atomic(
            state / "anchor",
            json.dumps([uid(), recipient, digest(allowed), ZERO]).encode(),
        )
        git_init(path)
        v = cls(path, state, keys=keys)
        v.append([], ZERO, initial=True)
        v._mark_reviewed()
        return v

    def __init__(
        self,
        path: Path,
        state: Path,
        *,
        read_only: bool = False,
        keys: Path | None = None,
    ):
        self.locations = locations(path, state, keys)
        self.path, self.state = map(private, self.locations[:2])
        check(not any(p.is_symlink() for p in self.path.rglob("*")))
        if keys is not None:
            check(
                not any(
                    safe(self.state / name).exists() for name in ("identity", "sign")
                )
            )
        root = self.locations[-1]
        self.identity = root / "identity"
        self.sign = safe(root / "sign")
        self.read_only = not self.sign.exists()
        if read_only and not self.read_only:
            raise Denied
        self.allowed = private(self.state / "allowed")
        self.anchor = private(self.state / "anchor")
        self.vault, self.recipient, self.pin, self.checkpoint = loads(
            self.anchor.read_bytes()
        )
        allowed = self.allowed.read_bytes()
        check(digest(allowed) == self.pin)
        if not self.read_only:
            check(allowed.split()[:3] == [b"owner", *public_signer(self.sign).split()])
        check(run("age-keygen", "--version").strip() == b"v1.4.0")
        check(public_recipient(self.identity) == self.recipient)
        check(run("age", "--version").strip() == b"v1.4.0")
        self.head = ZERO
        self.rows = {}
        self.files = {}
        self.revisions = {}

    def git(self, *args, data: bytes = b"") -> bytes:
        # Only engine-created bare repositories are used locally.
        config = safe(self.path / "config").read_text()
        check(
            re.fullmatch(
                r"\[core\]\s+repositoryformatversion = 0\s+(?:filemode = (?:true|false)\s+)?bare = true\s*(?:ignorecase = true\s*)?(?:precomposeunicode = true\s*)?",
                config,
            )
        )
        for name in ("objects/info/alternates", "info/grafts", "shallow", "commondir"):
            check(not safe(self.path / name).exists())
        return run(
            "git",
            "--git-dir",
            self.path,
            "-c",
            "core.hooksPath=" + os.devnull,
            "-c",
            "gc.auto=0",
            "-c",
            "fetch.fsckObjects=true",
            "-c",
            "user.name=Owner",
            "-c",
            "user.email=owner@example.invalid",
            "-c",
            "gpg.format=ssh",
            "-c",
            "user.signingkey=" + str(self.sign),
            "-c",
            "gpg.ssh.allowedSignersFile=" + str(self.allowed),
            *args,
            data=data,
            cwd=self.path,
        )

    @contextmanager
    def locked(self):
        import fcntl

        with safe(self.state / "lock").open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield

    def current(self) -> str:
        return self.git("rev-parse", "--verify", MAIN).decode().strip()

    def guard(self, base: str) -> None:
        if (
            self.head != base
            or self.current() != base
            or loads(self.anchor.read_bytes())[-1] != base
        ):
            raise Conflict

    def encrypt(self, data: bytes) -> bytes:
        check(len(data) <= LIMIT)
        return run("age", "-r", self.recipient, data=data)

    def decrypt(self, data: bytes) -> bytes:
        check(
            len(data) <= LIMIT + 4096
            and data.startswith(b"age-encryption.org/v1\n-> X25519 ")
        )
        plain = run("age", "-d", "-i", self.identity, data=data)
        check(len(plain) <= LIMIT)
        return plain

    @property
    def reviewed(self) -> bool:
        # Local trust decision. Neither Git bundles nor fetch carry this file.
        path = safe(self.path / "punk-review")
        return (
            path.exists()
            and private(path).read_bytes() == digest(self.vault.encode()).encode()
        )

    def _mark_reviewed(self) -> None:
        self.require_writer()
        atomic(self.path / "punk-review", digest(self.vault.encode()).encode())

    def require_review(self) -> None:
        self.require_writer()
        if not self.reviewed:
            raise Denied

    def reconcile(self, trusted_head: str) -> None:
        """Owner confirms a separately trusted revision, never a remote claim."""
        with self.locked():
            self.guard(self.head)
            if trusted_head != self.head:
                raise Conflict
            self._mark_reviewed()

    def require_writer(self) -> None:
        if self.read_only:
            raise Denied
        private(self.sign)

    def save(self, head: str) -> None:
        self.require_writer()
        atomic(
            self.anchor,
            json.dumps([self.vault, self.recipient, self.pin, head]).encode(),
        )
        self.head = self.checkpoint = head

    def append(self, rows: list[Record], base: str, *, initial: bool = False) -> str:
        self.require_writer()
        with self.locked():
            if initial:
                check(self.checkpoint == base == ZERO and not rows)
            else:
                self.guard(base)
                check(rows)
            rows = [Record.parse(r.model_dump_json()) for r in rows]
            combined = validate([*self.rows.values(), *rows])
            files = self.files.copy()
            tx = uid()
            pieces = list(batches(rows)) or [b""]
            for i, piece in enumerate(pieces):
                name = uid() + ".age"
                header = json.dumps(
                    [1, self.vault, self.recipient, tx, i, len(pieces), name, base]
                ).encode()
                blob = self.encrypt(header + b"\n" + piece)
                files[name] = (
                    self.git("hash-object", "-w", "--stdin", data=blob).decode().strip()
                )
            listing = "".join(
                f"100644 blob {sha}\t{name}\n" for name, sha in sorted(files.items())
            )
            subtree = self.git("mktree", data=listing.encode()).strip()
            tree = self.git(
                "mktree", data=b"040000 tree " + subtree + b"\tobjects\n"
            ).strip()
            parents = [] if initial else ["-p", base]
            head = (
                self.git(
                    "commit-tree", "-S", tree, *parents, "-m", "Encrypted revision"
                )
                .decode()
                .strip()
            )
            self.git("verify-commit", head)
            self.git("update-ref", MAIN, head, base)
            self.save(head)
            self.files, self.rows = files, combined
            self.revisions.update({r.id: head for r in rows})
            return head

    def read(self, head: str):
        check(re.fullmatch("[0-9a-f]{40}", head) and self.checkpoint != ZERO)
        chain = (
            self.git("rev-list", "--reverse", "--parents", head).decode().splitlines()
        )
        check(self.checkpoint in [line.split()[0] for line in chain])
        previous = ZERO
        files = {}
        rows = []
        revisions = {}
        for line in chain:
            rev, *parents = line.split()
            check(parents == ([] if previous == ZERO else [previous]))
            self.git("verify-commit", rev)
            entries = {}
            for entry in self.git("ls-tree", "-r", "-l", rev).decode().splitlines():
                match = re.fullmatch(
                    r"100644 blob ([a-f0-9]{40}) +([0-9]+)\tobjects/([a-f0-9-]{36}\.age)",
                    entry,
                )
                check(match and int(match[2]) <= LIMIT + 4096)
                entries[match[3]] = match[1]
            check(files.items() <= entries.items() and len(entries) > len(files))
            parts = {}
            transaction = None
            for name in entries.keys() - files.keys():
                blob = self.git("cat-file", "blob", entries[name])
                check(
                    self.git("hash-object", "--stdin", data=blob).strip().decode()
                    == entries[name]
                )
                header, *lines = self.decrypt(blob).split(b"\n")
                version, vault, recipient, tx, i, count, batch, parent = loads(header)
                check(
                    [version, vault, recipient, batch, parent]
                    == [1, self.vault, self.recipient, name, previous]
                )
                check(
                    transaction in (None, tx)
                    and count == len(entries) - len(files)
                    and i not in parts
                )
                transaction = tx
                check(lines.pop() == b"" and len(lines) <= 256)
                parts[i] = [Record.parse(x) for x in lines]
            for i in range(len(parts)):
                rows.extend(parts[i])
                revisions.update({r.id: rev for r in parts[i]})
            previous, files = rev, entries
        check(previous == head)
        return validate(rows), files, revisions

    def open(self):
        with self.locked():
            head = self.current()
            self.checkpoint = loads(self.anchor.read_bytes())[-1]
            self.git("fsck", "--strict", "--no-reflogs", head)
            self.rows, self.files, self.revisions = self.read(head)
            if self.read_only and self.checkpoint != head:
                raise Conflict
            self.head = head
            if self.checkpoint != head:
                self.save(head)
        return self

    def receipt_inventory(self) -> tuple[int, str]:
        # Only ciphertext and existing opaque filenames contribute to this digest.
        h = hashlib.sha256()
        count = 0
        for path in sorted(self.state.glob("*.age")):
            if re.fullmatch("[0-9a-f-]{36}\\.age", path.name):
                h.update(path.name.encode())
                h.update(hashlib.sha256(private(path).read_bytes()).digest())
                count += 1
        return count, h.hexdigest()

    def coverage(self) -> str:
        path = safe(self.state / "coverage.age")
        if not path.exists():
            return (
                "No local receipt checkpoint. Back up the owner directory separately."
            )
        vault, head, count, fingerprint = loads(
            self.decrypt(private(path).read_bytes())
        )
        check(vault == self.vault)
        current, actual = self.receipt_inventory()
        if current > count:
            return "Receipt set grew since backup. Refresh the protected owner copy."
        if current < count or actual != fingerprint:
            return "Receipt inventory incomplete or changed. Check the protected copy."
        if head != self.head:
            return "History changed since the last local backup. Create a new bundle and protect the matching owner copy."
        return f"Receipts match local backup checkpoint {head} ({count}). Verify the independent copy."

    def backup(self, target: Path) -> None:
        self.require_writer()
        target = safe(target)
        separate(*self.locations, target)
        check(not target.exists())
        with self.locked():
            self.guard(self.head)
            self.git("bundle", "create", target, MAIN)
            self.git("bundle", "verify", target)
            checkpoint = [self.vault, self.head, *self.receipt_inventory()]
            atomic(
                self.state / "coverage.age",
                self.encrypt(json.dumps(checkpoint).encode()),
            )

    def fetch(self, remote: str, *, fresh: bool = False) -> None:
        self.require_writer()
        with self.locked():
            if fresh:
                check(self.head == ZERO)
            else:
                self.guard(self.head)
            self.git(
                "fetch",
                "--no-tags",
                "--no-write-fetch-head",
                "--",
                remote,
                MAIN + ":refs/incoming/" + (name := uid()),
            )
            head = self.git("rev-parse", "refs/incoming/" + name).decode().strip()
            self.checkpoint = loads(self.anchor.read_bytes())[-1]
            self.git("fsck", "--strict", "--no-reflogs", head)
            rows, files, revisions = self.read(head)
            self.git("update-ref", MAIN, head, self.head)
            self.save(head)
            self.rows, self.files, self.revisions = rows, files, revisions

    def push(self, remote: str) -> None:
        self.require_review()
        with self.locked():
            self.guard(self.head)
            self.git("push", "--", remote, MAIN + ":" + MAIN)
            check(
                self.git("ls-remote", "--", remote, MAIN).split()
                == [self.head.encode(), MAIN.encode()]
            )

    @classmethod
    def restore(cls, path: Path, state: Path, remote: str, *, keys: Path | None = None):
        path = safe(path)
        locations(path, state, keys)
        git_init(path)
        v = cls(path, state, keys=keys)
        v.fetch(remote, fresh=True)
        return v

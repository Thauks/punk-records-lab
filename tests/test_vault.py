import shutil

import pytest

from punk_records.fixture import fact, sample
from punk_records.vault import Conflict, Integrity, Vault, git_init


@pytest.fixture
def vault(tmp_path):
    v = Vault.create(tmp_path / "data", tmp_path / "keys")
    v.append(sample(), v.head)
    return v


@pytest.mark.recovery
def test_restore(vault, tmp_path):
    v = vault
    v.backup(tmp_path / "copy")
    state = tmp_path / "second"
    shutil.copytree(v.state, state)
    other = Vault.restore(tmp_path / "new", state, str(tmp_path / "copy"))
    assert other.rows == v.rows and other.revisions == v.revisions
    remote = tmp_path / "remote"
    git_init(remote)
    v.push(str(remote))
    v.append([fact(77, "local")], v.head)
    assert other.open().rows != v.rows
    with pytest.raises(ValueError):
        v.fetch(str(remote))
    v.push(str(remote))
    other.fetch(str(remote))
    assert other.open().rows == v.rows


@pytest.mark.privacy
def test_cipher(vault):
    v = vault
    data = v.encrypt(b"secret")
    for bad in [data[:-1], data[:-1] + bytes([data[-1] ^ 1])]:
        with pytest.raises(Integrity):
            v.decrypt(bad)
    for p in v.path.rglob("*"):
        if p.is_file():
            assert b"Confidential rehearsal" not in p.read_bytes()
    assert v.open().rows


def test_stale(vault):
    base = vault.head
    vault.append([fact(55, "local")], base)
    with pytest.raises(Conflict):
        vault.append([fact(56, "other")], base)
    vault.git("update-ref", "refs/heads/main", base)
    with pytest.raises(ValueError):
        vault.open()


@pytest.mark.privacy
@pytest.mark.parametrize("stage", ["hash-object", "commit-tree", "update-ref"])
def test_interrupt(stage, vault, monkeypatch):
    v = vault
    old = v.head
    git = v.git

    def fail(*args, **kwargs):
        if args[0] == stage:
            raise OSError("out of space")
        return git(*args, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(v, "git", fail)
        with pytest.raises(OSError):
            v.append([fact(76, "local")], old)
    assert v.open().head == old and len(v.rows) == len(sample())


@pytest.mark.privacy
def test_bad_tree_and_signer(vault, tmp_path):
    v = vault
    other = Vault.create(tmp_path / "other", tmp_path / "other-keys")
    old = v.head
    with pytest.raises(Integrity):
        other.decrypt(v.encrypt(b"private"))
    tree = v.git("mktree", data=b"").strip()
    for sign in [[], ["-S"], ["-c", "user.signingkey=" + str(other.sign)]]:
        args = (
            sign + ["commit-tree", "-S"] if len(sign) == 2 else ["commit-tree", *sign]
        )
        bad = v.git(*args, tree, "-p", old, "-m", "invalid").decode().strip()
        if sign != ["-S"]:
            with pytest.raises(Integrity):
                v.git("verify-commit", bad)
        with pytest.raises((Integrity, ValueError)):
            v.read(bad)
        assert v.current() == old


@pytest.mark.privacy
def test_canaries(vault, tmp_path):
    import base64
    import secrets

    v = vault
    token = secrets.token_hex(24).encode()
    v.append([fact(99, token.decode())], v.head)
    bundle = tmp_path / "copy"
    v.backup(bundle)
    objects = v.git("cat-file", "--batch-all-objects", "--batch")
    for pattern in (token, base64.b64encode(token), token.hex().encode()):
        assert pattern not in objects and pattern not in bundle.read_bytes()
    assert v.open().rows == v.rows


@pytest.mark.recovery
def test_missing_anchor_and_lost_ack(vault, tmp_path, monkeypatch):
    v = vault
    remote = tmp_path / "remote"
    git_init(remote)
    git = v.git

    def lost(*args, **kw):
        if args[0] == "ls-remote":
            raise Integrity
        return git(*args, **kw)

    monkeypatch.setattr(v, "git", lost)
    with pytest.raises(Integrity):
        v.push(str(remote))
    v.anchor.unlink()
    with pytest.raises(FileNotFoundError):
        Vault.restore(tmp_path / "restore", v.state, str(remote))


def test_paths(tmp_path):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    with pytest.raises(ValueError):
        Vault.create(tmp_path / "data", repo / "keys")
    with pytest.raises(ValueError):
        Vault.create(tmp_path / "data", tmp_path / "data" / "keys")


@pytest.mark.privacy
def test_substituted_header(vault):
    import json

    from punk_records.model import uid

    v = vault
    name = uid() + ".age"
    batch = v.encrypt(
        json.dumps([1, uid(), v.recipient, uid(), 0, 1, name, v.head]).encode() + b"\n"
    )
    sha = v.git("hash-object", "-w", "--stdin", data=batch).decode().strip()
    files = v.files | {name: sha}
    listing = "".join(f"100644 blob {oid}\t{n}\n" for n, oid in sorted(files.items()))
    subtree = v.git("mktree", data=listing.encode()).strip()
    tree = v.git("mktree", data=b"040000 tree " + subtree + b"\tobjects\n").strip()
    bad = (
        v.git("commit-tree", "-S", tree, "-p", v.head, "-m", "fixture").decode().strip()
    )
    with pytest.raises(ValueError):
        v.read(bad)
    assert v.head == v.current()


@pytest.mark.privacy
def test_explicit_reader_rejects_writer_profile(vault):
    from punk_records import cli
    from punk_records.vault import Denied

    with pytest.raises(Denied):
        Vault(vault.path, vault.state, read_only=True)
    args = ["--vault", str(vault.path), "--owner", str(vault.state)]
    with pytest.raises(Denied):
        cli.execute(cli.parser().parse_args([*args, "--read-only", "verify"]))
    assert vault.sign.exists()
    assert Vault(vault.path, vault.state).open().head == vault.head


@pytest.mark.privacy
@pytest.mark.parametrize("explicit", [False, True])
def test_signer_free_profile(vault, tmp_path, explicit: bool):
    from punk_records.fixture import at
    from punk_records.query import Index, approve
    from punk_records.vault import Denied

    profile = tmp_path / "reader"
    profile.mkdir(mode=0o700)
    for name in ("identity", "anchor", "allowed"):
        shutil.copy2(vault.state / name, profile / name)
    v = Vault(vault.path, profile, read_only=explicit).open()
    assert v.read_only and not v.sign.exists()
    idx = Index(v.rows, v.head, v.revisions, at)
    idx.select("assistant-demo")
    assert idx.search("meeting day")[0][1] == "Thursday"
    with pytest.raises(Denied):
        v.append([fact(99, "local")], v.head)
    with pytest.raises(Denied):
        approve(
            v,
            idx,
            idx.packet("Thursday"),
            "Thursday",
            512,
            None,
            None,
            "assistant-demo",
        )
    with pytest.raises(Denied):
        v.push("unused")
    assert v.current() == vault.head


@pytest.mark.recovery
@pytest.mark.privacy
def test_independent_policy_recovery(vault, tmp_path):
    from punk_records.edit import reset_grants
    from punk_records.fixture import at
    from punk_records.obsidian import Workspace
    from punk_records.query import Index, approve
    from punk_records.vault import Denied

    bundle = tmp_path / "copy"
    vault.backup(bundle)

    def restore(name):
        keys = tmp_path / (name + "-keys")
        shutil.copytree(vault.state, keys)
        return Vault.restore(tmp_path / name, keys, str(bundle))

    a = restore("a")
    b = restore("b")
    assert not a.open().reviewed and a.rows == vault.rows
    idx = Index(a.rows, a.head, a.revisions, at)
    idx.select("assistant-demo")
    pkt = idx.packet("Thursday")
    with pytest.raises(Denied):
        approve(a, idx, pkt, "Thursday", 512, None, None, "assistant-demo")
    with pytest.raises(Denied):
        Workspace(a, tmp_path / "notes")
    with pytest.raises(Denied):
        a.push("unused")
    trusted = vault.head
    vault.append([fact(101, "later", predicate="item")], trusted)
    with pytest.raises(Conflict):
        b.reconcile(vault.head)
    assert not b.reviewed
    reset_grants(b)
    assert b.open().reviewed
    after = Index(b.rows, b.head, b.revisions, at)
    after.select("assistant-demo")
    assert not after.packet("Thursday")
    # Recover the newest state, then compare with the independently held head.
    a.fetch(str(vault.path))
    assert not a.reviewed
    a.reconcile(vault.head)
    assert a.open().reviewed

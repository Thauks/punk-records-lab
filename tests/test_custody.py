"""Disposable owner-provisioned files. No provider or account access."""

import shutil

import pytest

from punk_records import cli
from punk_records.fixture import at, sample
from punk_records.obsidian import Workspace
from punk_records.query import Index, approve, trace
from punk_records.vault import Denied, Vault, run

pytestmark = [pytest.mark.privacy, pytest.mark.recovery]


def provision(path):
    path.mkdir(mode=0o700)
    run("age-keygen", "-pq=false", "-o", path / "identity")
    run(
        "ssh-keygen",
        "-q",
        "-t",
        "ed25519",
        "-N",
        "",
        "-C",
        "synthetic",
        "-f",
        path / "sign",
    )
    (path / "sign.pub").unlink()
    return path


@pytest.fixture
def external(tmp_path):
    keys = provision(tmp_path / "external")
    v = Vault.create(tmp_path / "data", tmp_path / "state", keys=keys)
    v.append(sample(), v.head)
    return v, keys


def test_external_backup_restore_and_reader(external, tmp_path, monkeypatch, capsys):
    v, keys = external
    idx = Index(v.rows, v.head, v.revisions, at)
    try:
        idx.select("orbit")
        assert not idx.packet("Thursday")
        idx.select("assistant-demo")
        pkt = idx.packet("Thursday")
        approve(v, idx, pkt, "Thursday", 512, None, None, "assistant-demo")
    finally:
        idx.close()
    bundle = tmp_path / "copy"
    v.backup(bundle)
    assert not {"sign", "sign.pub", "identity"} & {f.name for f in v.state.iterdir()}
    assert {p.name for p in keys.iterdir()} == {"identity", "sign"}
    assert str(keys).encode() not in (v.state / "anchor").read_bytes()
    paired = shutil.copytree(v.state, tmp_path / "recovery")
    relocated = keys.rename(tmp_path / "relocated")
    restored = Vault.restore(tmp_path / "fresh", paired, str(bundle), keys=relocated)
    assert restored.rows == v.rows and not restored.reviewed
    assert trace(restored, pkt.refs[0][0])[1] == v.head
    restored.reconcile(v.head)
    reader = tmp_path / "reader"
    reader.mkdir(mode=0o700)
    shutil.copy2(relocated / "identity", reader)
    inspection = Vault(restored.path, paired, keys=reader, read_only=True).open()
    assert inspection.rows == v.rows
    answers = iter(["", "", "Thursday"])
    monkeypatch.setattr(cli, "ask", lambda _: next(answers))
    cli.history(inspection)
    assert "assistant-demo (literal)" in capsys.readouterr().err
    with pytest.raises(Denied):
        inspection.append([], inspection.head)
    with pytest.raises(Denied):
        Vault(restored.path, paired, keys=relocated, read_only=True)
    with pytest.raises(FileNotFoundError):
        Vault(restored.path, paired)


@pytest.mark.parametrize("filename", ["sign", "identity"])
def test_refuse_mixed_or_wrong_profile(external, tmp_path, filename):
    v, keys = external
    other = provision(tmp_path / "other")
    shutil.copy2(keys / filename, v.state)
    with pytest.raises(ValueError):
        Vault(v.path, v.state, keys=keys)
    (v.state / filename).unlink()
    shutil.copy2(other / filename, keys)
    with pytest.raises(ValueError):
        Vault(v.path, v.state, keys=keys)
    assert v.current() == v.head


def test_directory_boundaries(external, tmp_path):
    v, keys = external
    for path in (keys / "export", keys):
        with pytest.raises(ValueError):
            v.backup(path)
        with pytest.raises(ValueError):
            Workspace(v, path)
    keys.chmod(0o755)
    with pytest.raises(ValueError):
        Vault(v.path, v.state, keys=keys)
    keys.chmod(0o700)
    (keys / "sign").chmod(0o644)
    with pytest.raises(ValueError):
        Vault(v.path, v.state, keys=keys)
    (keys / "sign").chmod(0o600)
    alias = tmp_path / "alias"
    alias.symlink_to(keys)
    with pytest.raises(ValueError):
        Vault(v.path, v.state, keys=alias)


def test_cli_external_rotation(tmp_path, monkeypatch):
    keys = provision(tmp_path / "external")
    path, state = tmp_path / "data", tmp_path / "state"
    new, fresh = tmp_path / "new", tmp_path / "fresh"

    def invoke(*command):
        replies = iter([str(new), str(fresh), "yes"])
        monkeypatch.setattr(cli, "ask", lambda _: next(replies))
        cli.execute(
            cli.parser().parse_args(
                [
                    "--vault",
                    str(path),
                    "--owner",
                    str(state),
                    "--keys",
                    str(keys),
                    *command,
                ]
            )
        )

    invoke("init")
    v = Vault(path, state, keys=keys).open()
    v.append(sample(), v.head)
    invoke("verify")
    with pytest.raises(Denied):
        invoke("rotate")
    replacement = provision(tmp_path / "replacement")
    for name in ("identity", "sign"):
        reused = shutil.copytree(replacement, tmp_path / name)
        shutil.copy2(keys / name, reused)
        with pytest.raises(ValueError):
            invoke("rotate", "--new-keys", str(reused))
        assert not new.exists() and not fresh.exists()
    invoke("rotate", "--new-keys", str(replacement))
    rotated = Vault(new, fresh, keys=replacement).open()
    assert rotated.rows == v.rows and rotated.recipient != v.recipient
    assert not (fresh / "identity").exists() and not (fresh / "sign").exists()
    assert Vault(path, state, keys=keys).open().head == v.head


def test_portable_vault_can_change_custody_without_rewriting(tmp_path):
    v = Vault.create(tmp_path / "data", tmp_path / "owner")
    v.append(sample(), v.head)
    keys = tmp_path / "external"
    keys.mkdir(mode=0o700)
    for name in ("identity", "sign"):
        (v.state / name).rename(keys / name)
    migrated = Vault(v.path, v.state, keys=keys).open()
    assert (migrated.head, migrated.rows) == (v.head, v.rows)


def test_external_init_never_generates_missing_keys(tmp_path):
    keys = tmp_path / "keys"
    keys.mkdir(mode=0o700)
    with pytest.raises(FileNotFoundError):
        Vault.create(tmp_path / "data", tmp_path / "state", keys=keys)
    assert not list(keys.iterdir())
    assert not (tmp_path / "data").exists() and not (tmp_path / "state").exists()


def test_setup_external_keys(tmp_path, monkeypatch):
    keys = provision(tmp_path / "keys")
    lab = tmp_path / "lab"
    monkeypatch.setattr(cli, "ask", lambda _: "yes")
    cli.execute(
        cli.parser().parse_args(["--lab", str(lab), "--keys", str(keys), "setup"])
    )
    vault = Vault(lab / "data.git", lab / "owner", keys=keys).open()
    assert not vault.rows
    assert not {"sign", "identity"} & {p.name for p in vault.state.iterdir()}


def test_first_session_external_access(external, capsys):
    from punk_records.edit import Proposal
    from punk_records.memory import review_private
    from punk_records.model import now, uid
    from punk_records.recall import Recall, Session

    v, _ = external
    Proposal(v.head, uid(), "project_status", "fact", "Ready", now(), "Atlas").accept(v)
    base = v.head
    assert not review_private(v, "orbit", lambda prompt: "")
    assert v.head == base
    assert review_private(v, "orbit", lambda prompt: "allow")
    answers = iter(["", "once"])
    session = Session(v, "orbit", lambda prompt: next(answers))
    try:
        q = Recall(
            subject="Atlas", predicate="project_status", question="Latest status?"
        )
        with pytest.raises(Denied):
            session.recall(q)
        assert v.receipt_inventory()[0] == 0
        assert session.recall(q)["evidence"][0]["text"] == "Ready"
    finally:
        session.close()
    assert not (v.state / "identity").exists() and not (v.state / "sign").exists()
    assert not capsys.readouterr().out

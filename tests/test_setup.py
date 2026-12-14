"""First run with disposable files outside Git."""

import pytest

from punk_records import cli
from punk_records.vault import Denied, Vault


def invoke(*args):
    cli.execute(cli.parser().parse_args(args))


@pytest.mark.recovery
def test_setup(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "ask", lambda _: "yes")
    invoke("setup")
    v = Vault(tmp_path / "punk-lab/data.git", tmp_path / "punk-lab/owner").open()
    assert not v.rows and v.reviewed
    invoke("--lab", "punk-lab", "verify")
    out = capsys.readouterr()
    assert not out.out and "Verified" in out.err
    original = v.head
    with pytest.raises(Denied):
        invoke("setup")
    assert v.open().head == original
    with pytest.raises(Denied):
        invoke("--lab", "punk-lab", "--owner", "elsewhere", "verify")


def test_setup_refusals(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "ask", lambda _: "")
    with pytest.raises(Denied):
        invoke("setup")
    assert not (tmp_path / "punk-lab").exists()
    monkeypatch.setenv("PATH", "")
    with pytest.raises(Denied):
        invoke("setup")
    assert "age-keygen" in capsys.readouterr().err
    assert not (tmp_path / "punk-lab").exists()


def test_setup_stops_before_creation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "ask", lambda _: "yes")

    def failed():
        raise cli.Integrity

    monkeypatch.setattr(cli, "demo", failed)
    with pytest.raises(Denied):
        invoke("setup")
    assert not (tmp_path / "punk-lab").exists()
    (tmp_path / ".git").mkdir()
    with pytest.raises(Denied):
        invoke("setup")
    with pytest.raises(Denied):
        invoke("--read-only", "setup")


def test_default_session(tmp_path, monkeypatch, capsys):
    from punk_records import bridge

    v = Vault.create(tmp_path / "data.git", tmp_path / "owner")
    seen = []
    monkeypatch.setattr(cli, "ask", lambda _: "assistant-demo")
    monkeypatch.setattr(
        bridge,
        "serve",
        lambda v, path, dest, review, *, review_access: seen.append(
            (path, dest, review_access)
        ),
    )
    with pytest.raises(Denied):
        invoke("--lab", str(tmp_path), "assist")
    assert not seen
    (tmp_path / "link").mkdir(mode=0o700)
    invoke("--lab", str(tmp_path), "assist")
    invoke("--lab", str(tmp_path), "assist", "--review-access")
    assert seen == [
        (tmp_path / "link/records.sock", "assistant-demo", flag)
        for flag in (False, True)
    ]
    with pytest.raises(Denied):
        invoke("--vault", str(v.path), "--owner", str(v.state), "assist")
    assert not capsys.readouterr().out


@pytest.mark.recovery
def test_guided_recovery(tmp_path, monkeypatch, capsys):
    import shutil

    from punk_records.model import now

    monkeypatch.chdir(tmp_path)
    lab = ("--lab", "punk-lab")
    fresh = ("--lab", "recovered")
    bundle = tmp_path / "history.bundle"

    def step(args, action, *answers):
        replies = iter(answers)
        monkeypatch.setattr(cli, "ask", lambda _: next(replies))
        invoke(*args, action)
        out = capsys.readouterr()
        assert not out.out
        return out.err

    step(lab, "setup", "yes")
    step(lab, "add", "", "decision", "fact", "Atlas", now(), "Example", "yes")
    report = step(lab, "backup", str(bundle))
    original = Vault(tmp_path / "punk-lab/data.git", tmp_path / "punk-lab/owner").open()
    assert original.head in report and "owner directory" in report
    with pytest.raises(Denied):
        step(fresh, "restore")
    assert not (tmp_path / "recovered/data.git").exists()
    shutil.copytree(original.state, tmp_path / "recovered/owner")
    restored = step(fresh, "restore", str(bundle))
    assert original.head in restored and "freshness unknown" in restored
    assert "Atlas" in step(fresh, "history", "", "", "decision")
    with pytest.raises(Denied):
        step(fresh, "context")
    step(fresh, "reconcile", original.head, "yes")
    assert "review complete locally" in step(fresh, "verify")
    step(lab, "add", "", "decision", "fact", "Later", now(), "Example", "yes")
    assert "History changed" in step(lab, "verify")

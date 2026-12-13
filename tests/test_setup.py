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

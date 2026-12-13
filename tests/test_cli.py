import json

import pytest

from punk_records import cli
from punk_records.model import now
from punk_records.vault import Vault


@pytest.mark.recovery
def test_owner(tmp_path, monkeypatch, capsys):
    path, state = tmp_path / "data", tmp_path / "state"

    def invoke(command, *answers):
        inputs = iter(answers)
        monkeypatch.setattr(cli, "ask", lambda _: next(inputs))
        cli.execute(
            cli.parser().parse_args(
                ["--vault", str(path), "--owner", str(state), *command.split()]
            )
        )
        return capsys.readouterr()

    invoke("init")
    args = cli.parser().parse_args(
        ["--vault", str(path), "--owner", str(state), "verify"]
    )
    args.action = "unknown"
    with pytest.raises(cli.Denied):
        cli.execute(args)
    invoke("add", "", "day", "fact", "Tuesday", now(), "Synthetic source", "yes")
    v = Vault(path, state).open()
    i = next(r.id for r in v.rows.values() if r.kind == "fact")
    assert not invoke("context", "agent", "", "", "Tuesday", "").out
    invoke("policy", i, "agent obsidian", "yes")
    grants = invoke("history", "", "", i)
    assert not grants.out and "agent (literal)" in grants.err
    assert "obsidian (literal)" in grants.err
    pkt = json.loads(
        invoke(
            "context",
            "agent",
            "",
            "",
            "Tuesday",
            "",
            "Weekly planning",
            "Which day?",
            "yes",
        ).out
    )
    assert pkt["evidence"][0]["text"] == "Tuesday"
    assert "Synthetic source" in invoke("trace", pkt["evidence"][0]["cite"]).err
    invoke("correct", i, "Friday", now(), "Reviewed", "yes")
    assert not invoke("context", "agent", "", "", "Tuesday", "").out
    assert "Local grants: none" in invoke("history", "", "", "Friday").err
    invoke("policy", i, "other", "yes")
    changed = invoke("history", "", "", i).err
    assert "other (literal)" in changed and "agent (literal)" not in changed
    invoke("policy", i, "", "yes")
    assert "Local grants: none" in invoke("history", "", "", i).err
    invoke("rotate", str(tmp_path / "new"), str(tmp_path / "newstate"), "yes")
    assert Vault(tmp_path / "new", tmp_path / "newstate").open().rows == v.open().rows


@pytest.mark.privacy
def test_handoff_distinguishes_delivery(tmp_path, monkeypatch, capsys):
    from punk_records.edit import Proposal, permissions
    from punk_records.model import uid
    from punk_records.query import Index
    from punk_records.vault import digest

    v = Vault.create(tmp_path / "data", tmp_path / "keys")
    i = Proposal(
        v.head, uid(), "meeting_day", "fact", "Friday", now(), "Calendar"
    ).accept(v)
    v.append([permissions(v, i, ["alpha", "beta"])], v.head)

    def handoff(dest):
        inputs = iter(
            [dest, "", "", "Friday", "", "Calendar planning", "Which day?", "yes"]
        )
        monkeypatch.setattr(cli, "ask", lambda _: next(inputs))
        idx = Index(v.rows, v.head, v.revisions)
        cli.query(v, idx, True)
        idx.close()
        return capsys.readouterr()

    a, b = handoff("alpha"), handoff("beta")
    for name, capture in [("alpha", a), ("beta", b)]:
        assert name in capture.err and "Calendar planning" in capture.err
        assert (
            "No delivery performed" in capture.err
            and digest(capture.out.encode()) in capture.err
        )
        assert "Calendar planning" not in capture.out and name not in capture.out
        for private in ("Which day?", v.rows[i].subject, "meeting_day"):
            assert private in capture.err and private not in capture.out
    assert a.out != b.out
    v.append([permissions(v, i, ["beta"])], v.head)
    assert not handoff("alpha").out


@pytest.mark.privacy
@pytest.mark.parametrize("scope", [(" ",), ("Team A", " ")])
def test_incomplete_handoff_writes_nothing(tmp_path, monkeypatch, capsys, scope):
    from punk_records.fixture import at, sample
    from punk_records.query import Index

    v = Vault.create(tmp_path / "data", tmp_path / "keys")
    v.append(sample(), v.head)
    before = v.receipt_inventory()
    inputs = iter(["assistant-demo", "", "", "Thursday", "", *scope])
    monkeypatch.setattr(cli, "ask", lambda _: next(inputs))
    idx = Index(v.rows, v.head, v.revisions, at)
    try:
        with pytest.raises(ValueError):
            cli.query(v, idx, True)
    finally:
        idx.close()
    assert not capsys.readouterr().out
    assert v.receipt_inventory() == before

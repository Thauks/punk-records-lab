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
    invoke("add", "", "day", "fact", "Tuesday", now(), "Synthetic source", "yes")
    v = Vault(path, state).open()
    i = next(r.id for r in v.rows.values() if r.kind == "fact")
    assert not invoke("context", "agent", "", "", "Tuesday", "").out
    invoke("policy", i, "agent obsidian", "yes")
    pkt = json.loads(invoke("context", "agent", "", "", "Tuesday", "", "yes").out)
    assert pkt["evidence"][0]["text"] == "Tuesday"
    assert "Synthetic source" in invoke("trace", pkt["evidence"][0]["cite"]).err
    invoke("correct", i, "Friday", now(), "Reviewed", "yes")
    assert not invoke("context", "agent", "", "", "Tuesday", "").out
    invoke("rotate", str(tmp_path / "new"), str(tmp_path / "newstate"), "yes")
    assert Vault(tmp_path / "new", tmp_path / "newstate").open().rows == v.open().rows

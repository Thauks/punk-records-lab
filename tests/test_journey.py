"""Cross-feature owner drill for the v0.1.0 challenge tracker."""

import json
import shutil

import pytest

from punk_records import cli
from punk_records.edit import permissions
from punk_records.fixture import at, fact, ident, sample
from punk_records.model import resolve
from punk_records.obsidian import Workspace
from punk_records.query import Index, approve, trace
from punk_records.vault import Denied, Vault


@pytest.mark.privacy
@pytest.mark.recovery
def test_new_operator(tmp_path, monkeypatch, capsys):
    original = Vault.create(tmp_path / "data", tmp_path / "owner")
    rows = sample()
    # Independent calendars share a value. Only the owner sees their names.
    rows[0] = rows[0].model_copy(update={"value": "Amber calendar"})
    other_source = rows[0].model_copy(
        update={"id": ident(82), "subject": ident(81), "value": "Slate calendar"}
    )
    rows[3] = rows[3].model_copy(update={"valid_until": at("06-10")})
    other = fact(
        80,
        "Thursday",
        subject=ident(81),
        source_id=other_source.id,
        policy_id=ident(21),
    )
    original.append([*rows, other_source, other], original.head)
    dest = "assistant-demo"
    idx = Index(original.rows, original.head, original.revisions, at)
    idx.select(dest, at("06-02"), at("06-02"))
    # Require an explicit subject even when the projected values differ.
    from punk_records.query import AmbiguousEvidence

    with pytest.raises(AmbiguousEvidence):
        idx.packet("meeting day")
    team = next(
        r.subject
        for r in original.rows.values()
        if r.kind == "source" and r.value == "Amber calendar"
    )
    q = "#" + next(
        i
        for i, _ in idx.by_predicate("meeting day")
        if original.rows[i].subject == team
    )
    historical = idx.packet(q)
    assert json.loads(historical.data)["evidence"][0]["text"] == "Tuesday"
    approve(original, idx, historical, q, 512, at("06-02"), at("06-02"), dest)
    idx.close()
    bundle = tmp_path / "copy"
    original.backup(bundle)
    shutil.copytree(original.state, tmp_path / "new-owner")
    recovered = Vault.restore(tmp_path / "fresh", tmp_path / "new-owner", str(bundle))
    assert not recovered.reviewed
    with pytest.raises(Denied):
        Workspace(recovered, tmp_path / "notes")
    receipt = trace(recovered, historical.refs[0][0])
    assert receipt[4]["known"] == at("06-02")
    assert recovered.rows[receipt[-1][0][1]].value == "Amber calendar"
    recovered.reconcile(original.head)

    # The operator starts with a team, no expected day or internal ID.
    subject = next(
        r.subject
        for r in recovered.rows.values()
        if r.kind == "source" and r.value == "Amber calendar"
    )
    idx = Index(recovered.rows, recovered.head, recovered.revisions, at)
    idx.select(dest, at("06-02"), at())
    choices = idx.by_predicate("meeting day")
    assert len(choices) == 2
    selection = next(
        n for n, (i, _) in enumerate(choices, 1) if recovered.rows[i].subject == subject
    )
    replies = iter(
        [
            dest,
            at("06-02"),
            at(),
            "@meeting day",
            str(selection),
            "128",
            "Amber",
            "Which day?",
            "yes",
        ]
    )
    monkeypatch.setattr(cli, "ask", lambda _: next(replies))
    cli.query(recovered, idx, True)
    packet = capsys.readouterr().out
    evidence = json.loads(packet)["evidence"]
    assert len(evidence) == 1 and evidence[0]["text"] == "Thursday"
    assert (
        len(packet.encode()) <= 128 and subject not in packet and "Amber" not in packet
    )
    assert trace(recovered, evidence[0]["cite"])[-1][0][1] == rows[0].id
    idx.close()

    w = Workspace(recovered, tmp_path / "notes")
    w.export(w.plan())
    recovered.append([fact(86, "Blue", predicate="color")], recovered.head)
    note = next(
        p
        for p in w.records.iterdir()
        if "Thursday" in p.read_text() and "Previous" in p.read_text()
    )
    note.write_text(note.read_text().replace("Thursday", "Friday"))
    alias = next(iter(w.review()))
    proposed = w.proposal(alias, at("06-06"))
    assert proposed.valid_until == at("06-10")
    new = w.accept(alias, proposed, lambda: at("06-06"))
    assert not w.review()
    key = (subject, "meeting_day")
    assert resolve(recovered.rows, at("06-07"), at("06-07"))[key][0].id == new
    assert all(
        r.id != new
        for r in resolve(recovered.rows, at("06-10"), at("06-10")).get(key, [])
    )
    recovered.append(
        [permissions(recovered, new, ["second"], lambda: at("06-07"))], recovered.head
    )
    idx = Index(
        recovered.rows, recovered.head, recovered.revisions, lambda: at("06-08")
    )
    idx.select(dest)
    assert not idx.packet("Friday")
    idx.select("second")
    assert idx.packet("Friday")
    idx.close()


@pytest.mark.recovery
def test_recovery_cli_status(tmp_path, monkeypatch, capsys):
    v = Vault.create(tmp_path / "data", tmp_path / "keys")
    v.append(sample(), v.head)
    bundle = tmp_path / "backup"
    v.backup(bundle)
    keys = tmp_path / "restored-owner"
    shutil.copytree(v.state, keys)
    args = ["--vault", str(tmp_path / "restored"), "--owner", str(keys)]

    def invoke(command, *answers):
        responses = iter(answers)
        monkeypatch.setattr(cli, "ask", lambda _: next(responses))
        cli.execute(cli.parser().parse_args([*args, command]))
        return capsys.readouterr()

    assert "freshness unknown" in invoke("restore", str(bundle)).err
    assert "freshness unknown" in invoke("verify").err
    pending = invoke("history", "", "", ident(2))
    assert "freshness unknown" in pending.err and not pending.out
    with pytest.raises(Denied):
        invoke("context")
    assert "Local policy review complete" in invoke("reconcile", "reset", "yes").err
    assert "review complete locally" in invoke("verify").err
    assert not invoke("context", "assistant-demo", "", "", "Thursday", "").out

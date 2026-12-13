from dataclasses import replace

import pytest

from punk_records.fixture import at, fact, ident, policy, sample
from punk_records.model import validate
from punk_records.query import AmbiguousEvidence, Index, approve, trace
from punk_records.vault import Vault

pytestmark = pytest.mark.privacy


def index(rows, clock=at):
    return Index(validate(rows), "head", {r.id: "head" for r in rows}, clock)


def test_scope():
    idx = index(sample())
    idx.select("assistant-demo")
    assert idx.search("Thursday") == [(ident(2), "Thursday")]
    for q in ["why", "rehearsal", "Tuesday", "OR NEAR", "🌳", "' OR 1=1", "*"]:
        assert not idx.packet(q)
    for budget in (128, 512, 2000):
        assert len(idx.packet("Thursday", budget).data) <= budget
    assert not idx.packet("Thursday", 5)
    idx.select("unknown")
    assert not idx.packet("Thursday")
    idx.select("budget-demo")
    assert idx.search("#" + ident(9)) == [(ident(9), "0.2500")]
    assert not idx.packet("600")


def test_hidden():
    rows = sample()
    rows[3] = rows[3].model_copy(update={"policy_id": None})
    idx = index(rows)
    idx.select("assistant-demo")
    assert not idx.packet("Tuesday") and not idx.packet("Thursday")
    rows.append(policy(50, stamp=at()).model_copy(update={"subject": ident(21)}))
    idx = index(rows)
    idx.select("assistant-demo", at("05-05"), at("05-06"))
    assert not idx.packet("Tuesday")


def test_boundary():
    time = [at()]
    idx = index(
        sample()
        + [
            fact(
                70,
                "Sunday",
                recorded_at=at(),
                valid_from=at("06-06"),
                supersedes=ident(2),
                policy_id=ident(21),
            )
        ],
        lambda: time[0],
    )
    idx.select("assistant-demo")
    assert idx.packet("Thursday")
    time[0] = at("06-06")
    idx.select("assistant-demo")
    assert idx.packet("Sunday")


def test_release(tmp_path):
    v = Vault.create(tmp_path / "data", tmp_path / "state")
    v.append(sample(), v.head)
    idx = Index(v.rows, v.head, v.revisions, at)
    dest = "assistant-demo"
    idx.select(dest)
    pkt = idx.packet("Thursday")

    def release(p):
        return approve(v, idx, p, "Thursday", 512, None, None, dest)

    with pytest.raises(ValueError):
        release(replace(pkt, data=b"edited"))
    assert release(pkt) == pkt.data
    assert trace(v, pkt.refs[0][0])[-1] == [[ident(2), ident(20), v.head]]


@pytest.mark.parametrize(
    "change", [{"value": "0"}, {"subject": ident(92)}, {"valid_from": None}]
)
def test_invalid_ratio(change):
    rows = sample()
    i = next(i for i, r in enumerate(rows) if r.id == ident(10))
    rows[i] = rows[i].model_copy(update=change)
    idx = index(rows)
    idx.select("budget-demo")
    assert not idx.packet("#" + ident(9))


def test_projection_and_ranking():
    rows = sample()
    extra = [
        fact(i, "Café sample", subject=ident(i), policy_id=ident(21)) for i in (80, 81)
    ]
    idx = index(rows + extra)
    idx.select("assistant-demo")
    assert [i for i, _ in idx.search('"cafe"')] == [ident(80), ident(81)]
    for budget in (128, 512):
        with pytest.raises(AmbiguousEvidence):
            idx.packet("cafe", budget)
    for n in (80, 81):
        assert idx.packet("#" + ident(n), 128).refs[0][1] == ident(n)

    def packet(rs):
        idx = index(rs)
        idx.select("assistant-demo")
        return idx.packet("Thursday", alias=lambda i: ident(88))

    assert packet(rows) == packet(rows + [fact(84, "Thursday", subject=ident(84))])
    idx.close()
    import sqlite3

    with pytest.raises(sqlite3.ProgrammingError):
        idx.search("cafe")


def test_unknown_date_and_conflict():
    idx = index(sample() + [fact(33, "Friday", valid_from=None)])
    idx.select("assistant-demo")
    assert idx.packet("Thursday")
    idx = index(sample() + [fact(33, "Friday")])
    idx.select("assistant-demo")
    assert (ident(90), "meeting_day") in idx.conflicts and not idx.packet("Thursday")


def test_changed_release(tmp_path):
    from punk_records.vault import Conflict

    v = Vault.create(tmp_path / "data", tmp_path / "keys")
    v.append(sample(), v.head)
    idx = Index(v.rows, v.head, v.revisions, at)
    idx.select("assistant-demo")
    pkt = idx.packet("Thursday")

    def release(dest):
        return approve(v, idx, pkt, "Thursday", 512, None, None, dest)

    with pytest.raises(ValueError):
        release("second")
    release("assistant-demo")
    with pytest.raises(ValueError):
        release("assistant-demo")
    v.append([policy(50, stamp=at()).model_copy(update={"subject": ident(21)})], v.head)
    with pytest.raises(Conflict):
        release("assistant-demo")


def test_memory_only(monkeypatch):
    import subprocess

    idx = index(sample())
    assert idx.db.execute("PRAGMA temp_store").fetchone() == (2,)
    assert all(not row[2] for row in idx.db.execute("PRAGMA database_list"))
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **kw: pytest.fail("unexpected process")
    )
    for _ in range(50):
        idx.select("assistant-demo")
        assert idx.packet("Thursday")


def test_predicate_lookup():
    idx = index(sample())
    idx.select("assistant-demo")
    for q in ("meeting day", "meeting_day", "@meeting day"):
        pkt = idx.packet(q)
        assert pkt.refs[0][1] == ident(2)
        assert (
            b"Thursday" in pkt.data
            and b"meeting" not in pkt.data
            and ident(90).encode() not in pkt.data
        )
    assert not idx.search("@reason")
    idx.select("unknown")
    assert not idx.search("@meeting_day")


def test_duplicate_hit_same_claim(monkeypatch):
    idx = index(sample())
    idx.select("assistant-demo")
    monkeypatch.setattr(idx, "candidates", lambda q: [(ident(2), "Thursday")] * 2)
    assert len(idx.packet("Thursday").refs) == 1


@pytest.mark.parametrize("count", [50, 250])
def test_scan_budget(count):
    rows = sample() + [
        fact(
            i,
            "atlas " + ("x" * 300 if i < count + 100 else "ok"),
            subject=ident(i),
            policy_id=ident(21),
        )
        for i in range(100, 101 + count)
    ]
    idx = index(rows)
    idx.select("assistant-demo")
    assert len(idx.search("atlas")) == 50
    pkt = idx.packet("atlas", 128)
    if count == 50:
        assert (
            len(pkt.data) <= 128
            and pkt.refs[0][1] == ident(150)
            and not idx.scan_limited
        )
    else:
        assert pkt is None and idx.scan_limited


def test_scope_receipt(tmp_path):
    from punk_records.query import encode
    from punk_records.vault import atomic, digest

    v = Vault.create(tmp_path / "data", tmp_path / "keys")
    v.append(sample(), v.head)
    d = "assistant-demo"
    idx = Index(v.rows, v.head, v.revisions, at)
    for day in ("06-02", "06-05"):
        idx.select(d, at(day), at())
        pkt = idx.packet("Thursday")
        approve(v, idx, pkt, "Thursday", 512, at(day), at(), d)
        alias = pkt.refs[0][0]
        receipt = trace(v, alias)
        assert receipt[4]["effective"] == at(day) and receipt[4]["known"] == at()
        assert receipt[4]["packet_sha256"] == digest(pkt.data)
        assert at(day).encode() not in pkt.data
    legacy = receipt[:4] + receipt[-1:]
    atomic(v.state / (alias + ".age"), v.encrypt(encode(legacy)))
    assert trace(v, alias)[4]["effective"] is None


def test_approval_boundary(tmp_path):
    v = Vault.create(tmp_path / "data", tmp_path / "keys")
    v.append(sample(), v.head)
    t = [at("06-02")]
    idx = Index(v.rows, v.head, v.revisions, lambda: t[0])
    idx.select("assistant-demo")
    pkt = idx.packet("Tuesday")
    t[0] = at()
    with pytest.raises(ValueError):
        approve(v, idx, pkt, "Tuesday", 512, None, None, "assistant-demo")


@pytest.mark.recovery
def test_receipt_coverage(tmp_path):
    import shutil

    v = Vault.create(tmp_path / "data", tmp_path / "state")
    v.append(sample(), v.head)
    v.backup(tmp_path / "before")
    old = v.head
    assert "match local" in v.coverage()
    idx = Index(v.rows, v.head, v.revisions, at)
    idx.select("assistant-demo")
    pkt = idx.packet("Thursday")
    approve(v, idx, pkt, "Thursday", 512, None, None, "assistant-demo")
    assert v.head == old and "grew" in v.coverage()
    v.backup(tmp_path / "after")
    shutil.copytree(v.state, tmp_path / "copy")
    other = Vault.restore(
        tmp_path / "restored", tmp_path / "copy", str(tmp_path / "after")
    )
    alias = pkt.refs[0][0]
    assert trace(other, alias) == trace(v, alias)
    assert "match local" in other.coverage()
    (other.state / (alias + ".age")).unlink()
    assert "incomplete" in other.coverage()


def test_conversational_fallback_stays_in_view():
    from punk_records.query import predicate_for

    idx = index(sample())
    try:
        idx.select("assistant-demo", at("06-02"), at("06-02"))
        assert idx.search("When do we meet?") == [(ident(1), "Tuesday")]
        idx.select("assistant-demo", at("06-02"), at())
        assert idx.search("Which weekday?") == [(ident(2), "Thursday")]
        assert not idx.search("when do we meet in Paris?")
        assert not idx.search("@which weekday")
        assert predicate_for("Project status?") == "project_status"
        idx.select("other")
        assert not idx.search("which weekday")
    finally:
        idx.close()


def test_invalid_clock_discards_previous_selection():
    idx = index(sample())
    try:
        idx.select("assistant-demo")
        assert idx.search("Thursday")
        with pytest.raises(ValueError):
            idx.select("other", "not a date")
        with pytest.raises(ValueError):
            idx.search("Thursday")
        with pytest.raises(ValueError):
            idx.by_predicate("meeting day")
        idx.select("other")
        assert not idx.packet("Thursday")
        idx.select("assistant-demo")
        assert idx.search("Thursday") == [(ident(2), "Thursday")]
    finally:
        idx.close()


def test_subject_filter_precedes_limit_and_respects_visibility():
    from punk_records.query import ASSISTANT_SOURCE

    source, grant = sample()[:2]
    rows = [grant]
    for i in range(60):
        group = ident(300 + i)
        src = source.model_copy(
            update={
                "id": ident(100 + i),
                "subject": group,
                "origin": "import",
                "value": ASSISTANT_SOURCE + f"Team {i}",
            }
        )
        rows.extend(
            [
                src,
                fact(
                    200 + i,
                    f"Day {i}",
                    source_id=src.id,
                    subject=group,
                    policy_id=grant.id,
                    assertion="import",
                ),
            ]
        )
    idx = index(rows)
    try:
        idx.select("assistant-demo")
        assert len(idx.by_predicate("meeting_day")) == 50
        assert idx.ranked("team  59", "meeting_day", "weekday") == [
            (ident(259), "Day 59")
        ]
        assert not idx.ranked("Team", "meeting_day", "weekday")
        assert not idx.search("Reviewed assistant suggestion")
        idx.select("other")
        assert not idx.ranked("Team 59", "meeting_day", "weekday")
        idx.select("assistant-demo", at("05-01", "01:00"), at("05-01", "02:00"))
        assert not idx.ranked("Team 59", "meeting_day", "weekday")
    finally:
        idx.close()

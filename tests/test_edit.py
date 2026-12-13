import pytest

from punk_records.demo import demo
from punk_records.edit import correction, permissions
from punk_records.fixture import at, fact, ident, sample
from punk_records.obsidian import Workspace
from punk_records.query import Index
from punk_records.vault import Conflict, Vault


@pytest.fixture
def view(tmp_path):
    v = Vault.create(tmp_path / "data", tmp_path / "owner")
    v.append(sample(), v.head)
    w = Workspace(v, tmp_path / "notes")
    w.export(w.plan())
    return w


@pytest.mark.privacy
def test_notes(view):
    w = view
    p = next(p for p in w.records.iterdir() if "Thursday" in p.read_text())
    assert "[[" in p.read_text()
    original = p.read_text()
    p = p.rename(w.records / "renamed.md")
    for text in [
        "[[../private]]",
        "![[secret]]",
        "https://example.invalid",
        "<img>",
        "[[other]]",
        "a" * 270000,
    ]:
        p.write_text(original.replace("Thursday", text))
        with pytest.raises(ValueError):
            w.review()
    for field in ["policy: open", "id: &alias foo", "id: *alias"]:
        p.write_text(original.replace("id:", field + "\nid:"))
        with pytest.raises(ValueError):
            w.review()
    p.write_text(original)
    other = w.records / "other.md"
    other.write_text(original)
    with pytest.raises(ValueError):
        w.review()
    other.unlink()
    other.symlink_to(p)
    with pytest.raises(ValueError):
        w.review()
    other.unlink()
    p.write_text(original.replace("Thursday", "Friday"))
    a = next(iter(w.review()))
    new = w.accept(a, w.proposal(a, at("06-06")), lambda: at("06-06"))
    assert p.read_text() == original
    assert not w.review()
    v = w.v
    idx = Index(v.rows, v.head, v.revisions, lambda: at("06-07"))
    idx.select("assistant-demo")
    assert not idx.packet("Friday") and not idx.packet("Thursday")
    v.append([permissions(v, new, ["obsidian"], lambda: at("06-07"))], v.head)
    w.export(w.plan())
    assert len(list(w.records.iterdir())) == 3 and not w.review()
    p.unlink()
    assert not w.review() and ident(2) in v.rows


def test_conflict(view):
    w = view
    p = next(w.records.iterdir())
    p.write_text(
        p.read_text()
        .replace("---\n", "---\n", 1)
        .replace("Tuesday", "Sunday")
        .replace("Thursday", "Sunday")
    )
    w.v.append([fact(78, "local")], w.v.head)
    with pytest.raises(Conflict):
        w.review()
    with pytest.raises(Conflict):
        w.plan()


def test_inbox(view):
    (view.inbox / "note.md").write_text("My draft")
    a = next(iter(view.review()))
    new = view.accept(a, view.proposal(a, at()), at)
    assert not view.review()
    p = correction(view.v, new, "New draft", at(), "Edited")
    p.accept(view.v, lambda: at("06-06"))
    with pytest.raises(Conflict):
        p.accept(view.v, lambda: at("06-07"))


@pytest.mark.recovery
def test_demo():
    demo()


def test_correct_interval(view, monkeypatch):
    from punk_records import cli
    from punk_records.model import resolve

    v = view.v
    parent = fact(80, "Tuesday", predicate="temporary", valid_until=at("06-10"))
    v.append([parent], v.head)
    p = correction(v, parent.id, "Friday", at("06-01"), "typo")
    assert p.valid_until == at("06-10")
    monkeypatch.setattr(cli, "ask", lambda _: "open")
    assert cli.review_interval(p).valid_until is None
    with pytest.raises(ValueError):
        correction(v, parent.id, "Friday", at("06-10"), "invalid")
    p.accept(v, at)
    key = parent.subject, parent.predicate
    assert resolve(v.rows, at("06-09"), at())[key][0].value == "Friday"
    assert resolve(v.rows, at("06-09"), at("06-02"))[key][0].value == "Tuesday"
    assert key not in resolve(v.rows, at("06-10"), at())


def test_unrelated_revision(view):
    v = view.v
    v.append([fact(89, "Blue", predicate="color")], v.head)
    for refresh in (False, True):
        w = Workspace(v, view.root)
        assert not w.plan()
        if refresh:
            w.export({})
        p = next(p for p in w.records.iterdir() if "Thursday" in p.read_text())
        old = p.read_bytes()
        p.write_bytes(old.replace(b"Thursday", b"Friday"))
        assert len(Workspace(v, w.root).review()) == 1
        assert b"Friday" in p.read_bytes()
        p.write_bytes(old)


def test_changed_permissions(view):
    from punk_records.fixture import policy

    v = view.v
    v.append([policy(88, stamp=at()).model_copy(update={"subject": ident(21)})], v.head)
    view.export(view.plan())
    p = next(p for p in view.records.iterdir() if "Thursday" in p.read_text())
    p.write_text(p.read_text().replace("Thursday", "Friday"))
    with pytest.raises(Conflict):
        Workspace(v, view.root).review()
    assert "Friday" in p.read_text()


def test_independent_drafts(view):
    for name in ("a.md", "b.md"):
        (view.inbox / name).write_text("Same text")
    changes = view.review()
    assert len(changes) == 2
    a = next(iter(changes))
    view.accept(a, view.proposal(a, at()), at)
    w = Workspace(view.v, view.root)
    assert len(w.review()) == 1
    b = next(iter(w.review()))
    assert b != a
    w.accept(b, w.proposal(b, at()), at)
    (w.inbox / "a.md").rename(w.inbox / "renamed.md")
    assert not Workspace(view.v, view.root).review()
    assert len([r for r in view.v.rows.values() if r.predicate == "inbox"]) == 2


def test_reuse_name_after_inbox_rename(view):
    original = view.inbox / "a.md"
    original.write_text("Accepted")
    key = next(iter(view.review()))
    view.accept(key, view.proposal(key, at()), at)
    head = view.v.head
    renamed = original.rename(view.inbox / "b.md")
    assert not Workspace(view.v, view.root).review()
    original.write_text("New draft")
    reopened = Workspace(view.v, view.root)
    assert list(reopened.review().values()) == [(original, "New draft")]
    assert renamed.read_text() == "Accepted"
    assert view.v.head == head


def test_ambiguous_rename_preserves_baseline(view):
    original = view.inbox / "a.md"
    original.write_text("Accepted")
    key = next(iter(view.review()))
    view.accept(key, view.proposal(key, at()), at)
    before = view.file.read_bytes()
    original.rename(view.inbox / "b.md")
    (view.inbox / "c.md").write_text("Accepted")
    with pytest.raises(Conflict):
        view.review()
    assert view.file.read_bytes() == before

import pytest

from punk_records.fixture import at, ident, policy, sample
from punk_records.recall import Recall, Session
from punk_records.vault import Conflict, Denied, Vault

pytestmark = pytest.mark.privacy


@pytest.fixture
def owner(tmp_path):
    v = Vault.create(tmp_path / "data", tmp_path / "owner")
    v.append(sample(), v.head)
    return v


def request(**kwargs):
    return Recall(
        subject="Blue", question="When do we meet?", predicate="meeting_day", **kwargs
    )


def test_repeat(owner):
    prompts = []
    timer = [0]
    s = Session(
        owner,
        "assistant-demo",
        lambda p: prompts.append(p) or "repeat",
        at,
        lambda: timer[0],
    )
    try:
        result = s.recall(request())
        assert result["evidence"][0]["text"] == "Thursday"
        assert "Mira" in prompts[0] and "Mira" not in str(result)
        assert result == s.recall(request()) and len(prompts) == 1
        timer[0] = 120
        assert result != s.recall(request())
        assert len(prompts) == 2
        old = s.recall(request(effective=at("06-02"), known=at("06-02")))
        assert old["evidence"][0]["text"] == "Tuesday"
        owner.append(
            [policy(21, stamp=at("06-06")).model_copy(update={"id": ident(777)})],
            owner.head,
        )
        with pytest.raises(Conflict):
            s.recall(request(effective=at("06-02"), known=at("06-02")))
    finally:
        s.close()


def test_cancel_and_denial(owner):
    replies = iter(["once", "no"])
    s = Session(owner, "assistant-demo", lambda p: next(replies), at)
    try:
        s.recall(request())
        before = owner.receipt_inventory()
        with pytest.raises(Denied):
            s.recall(request())
        with pytest.raises(Denied):
            s.recall(Recall(subject="Blue", question="Why?", predicate="reason"))
        assert owner.receipt_inventory() == before
        with pytest.raises(ValueError):
            request(known=at())
        with pytest.raises(ValueError):
            request(destination="other")
    finally:
        s.close()


def test_repeat_crosses_time_boundary(owner):
    day = ["06-02"]
    replies = iter(["repeat", "once"])
    s = Session(owner, "assistant-demo", lambda p: next(replies), lambda: at(day[0]))
    try:
        assert s.recall(request())["evidence"][0]["text"] == "Tuesday"
        day[0] = "06-05"
        assert s.recall(request())["evidence"][0]["text"] == "Thursday"
    finally:
        s.close()

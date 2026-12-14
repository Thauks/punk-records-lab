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


def test_local_capture(owner):
    from punk_records.memory import Memory, propose
    from punk_records.query import Policy

    replies = iter(["yes", "save"])
    s = Session(owner, "assistant-demo", lambda p: next(replies), at)
    before = owner.head
    args = {"subject": "Demo", "predicate": "decision", "text": "Review privately"}
    try:
        for invalid in [
            {"grants": ["assistant-demo"]},
            {"text": " "},
            {"text": "AGE-SECRET-KEY-example"},
        ]:
            with pytest.raises(ValueError):
                Memory(**(args | invalid))
        with pytest.raises(Denied):
            propose(s, Memory(**args))
        assert owner.head == before
        assert propose(s, Memory(**args))["status"] == "accepted_locally"
        new = next(r for r in owner.rows.values() if r.predicate == "decision")
        assert not Policy(owner.rows).grant(new, "assistant-demo")
        assert new.assertion == "import"
        with pytest.raises(Denied):
            s.recall(Recall(subject="Demo", question="Decision?", predicate="decision"))
    finally:
        s.close()


def test_only_last_citation_can_correct(owner):
    from punk_records.memory import Memory, propose
    from punk_records.model import uid

    replies = iter(["once", "once", "save"])
    s = Session(owner, "assistant-demo", lambda p: next(replies), at)
    try:

        def update(cite):
            return propose(
                s,
                Memory(
                    subject="Blue",
                    predicate="meeting_day",
                    text="Friday",
                    replaces=cite,
                ),
            )

        older = s.recall(request())["evidence"][0]["cite"]
        alias = s.recall(request())["evidence"][0]["cite"]
        for target in (uid(), ident(2), older):
            with pytest.raises(ValueError):
                update(target)
        assert update(alias)["sharing"] == "private"
        with pytest.raises(Denied):
            update(alias)
        with pytest.raises(Denied):
            s.recall(request())
    finally:
        s.close()


def test_correction_retains_end_and_rechecks_timeout(tmp_path):
    from punk_records.edit import Proposal, permissions
    from punk_records.memory import Memory, propose
    from punk_records.model import uid

    v = Vault.create(tmp_path / "vault", tmp_path / "keys")
    i = Proposal(
        v.head,
        uid(),
        "meeting_day",
        "fact",
        "Friday",
        at("06-01"),
        "Calendar",
        valid_until=at("06-10"),
    ).accept(v, lambda: at("06-01"))
    v.append([permissions(v, i, ["assistant-demo"], lambda: at("06-02"))], v.head)
    ticks = [0]

    def choose(prompt):
        if "Type save" in prompt:
            ticks[0] += 120
            return "save"
        return "once"

    s = Session(v, "assistant-demo", choose, at, lambda: ticks[0])

    def edit():
        cite = s.recall(request())["evidence"][0]["cite"]
        propose(
            s,
            Memory(
                subject="Blue", predicate="meeting_day", text="Sunday", replaces=cite
            ),
        )

    try:
        before = v.head
        with pytest.raises(ValueError):
            edit()
        assert v.head == before
        s.review = lambda prompt: "save" if "Type save" in prompt else "once"
        edit()
        assert next(r for r in v.rows.values() if r.supersedes == i).valid_until == at(
            "06-10"
        )
    finally:
        s.close()


@pytest.mark.parametrize(
    "same_source,other", [(True, "Monday"), (False, "Monday"), (True, "Friday")]
)
def test_owner_selects_source_without_ids(tmp_path, same_source, other):
    from punk_records.edit import Proposal, permissions
    from punk_records.model import uid
    from punk_records.query import trace

    v = Vault.create(tmp_path / "data", tmp_path / "owner")
    for number in range(2):
        source = "Blue calendar" if same_source or number == 0 else "Green calendar"
        i = Proposal(
            v.head,
            uid(),
            "meeting_day",
            "fact",
            other if number else "Monday",
            at("06-01"),
            source,
        ).accept(v, lambda: at("06-01"))
        v.append([permissions(v, i, ["assistant-demo"], lambda: at("06-02"))], v.head)

    def review(prompt):
        if "Select one number" in prompt:
            return next(
                line.split(".")[0]
                for line in prompt.splitlines()
                if "Blue calendar" in line and (other == "Monday" or "Monday" in line)
            )
        if '"evidence"' not in prompt:
            assert "Blue calendar" in prompt and "Monday" in prompt
            return "details"
        return "once"

    s = Session(v, "assistant-demo", review, at)
    try:
        if same_source and other == "Monday":
            with pytest.raises(Denied):
                s.recall(request())
            assert v.receipt_inventory()[0] == 0
        else:
            result = s.recall(request())
            receipt = trace(v, result["evidence"][0]["cite"])
            assert v.rows[receipt[-1][0][1]].value == "Blue calendar"
            assert "calendar" not in str(result) and "Friday" not in str(result)
            assert result["evidence"][0]["text"] == "Monday"
    finally:
        s.close()


def test_local_review_cannot_be_skipped(owner, tmp_path):
    import shutil

    bundle = tmp_path / "bundle"
    owner.backup(bundle)
    profile = tmp_path / "copy"
    shutil.copytree(owner.state, profile)
    recovered = Vault.restore(tmp_path / "restored", profile, str(bundle))
    with pytest.raises(Denied):
        Session(recovered, "assistant-demo", lambda _: "repeat", at)

    def changed(prompt):
        owner.append(
            [policy(21, stamp=at("06-06")).model_copy(update={"id": ident(777)})],
            owner.head,
        )
        return "once"

    session = Session(owner, "assistant-demo", changed, at)
    try:
        with pytest.raises(Conflict):
            session.recall(request())
        assert owner.receipt_inventory()[0] == 0
    finally:
        session.close()


@pytest.mark.parametrize("choice", ["allow", "", "yes", None])
def test_future_access_needs_separate_owner_choice(owner, choice):
    from punk_records.edit import permissions
    from punk_records.memory import Memory, propose
    from punk_records.query import trace

    args = {"subject": "Atlas", "predicate": "project_status"}
    query = Recall(**args, question="Where did we leave off?")
    decisions = iter(["save-review", choice])
    times = iter([at("06-06"), at("06-06"), at("06-07")])

    def review(prompt):
        answer = next(decisions)
        if answer is None:
            raise Denied
        return answer

    s = Session(owner, "orbit", review, lambda: next(times))
    try:
        result = propose(s, Memory(**args, text="Review the headings"))
        assert result["status"] == "accepted_locally"
        assert result["sharing"] == (
            "eligible_for_review" if choice == "allow" else "private"
        )
        assert owner.receipt_inventory()[0] == 0
    finally:
        s.close()

    reopened = Vault(owner.path, owner.state).open()

    def unexpected(prompt):
        pytest.fail("No prompt for ineligible destination")

    other = Session(reopened, "relay", unexpected, lambda: at("06-08"))
    try:
        with pytest.raises(Denied):
            other.recall(query)
    finally:
        other.close()
    replies = iter(["cancel", "once"] if choice == "allow" else [])
    fresh = Session(reopened, "orbit", lambda p: next(replies), lambda: at("06-08"))
    try:
        with pytest.raises(Denied):
            fresh.recall(query)
        assert reopened.receipt_inventory()[0] == 0
        if choice == "allow":
            evidence = fresh.recall(query)["evidence"][0]
            assert evidence["text"] == "Review the headings"
            record = trace(reopened, evidence["cite"])[-1][0][0]
            reopened.append(
                [permissions(reopened, record, [], lambda: at("06-09"))], reopened.head
            )
            with pytest.raises(Conflict):
                fresh.recall(query)
    finally:
        fresh.close()


def test_access_review_does_not_follow_a_changed_head(owner):
    from punk_records.memory import Memory, propose
    from punk_records.query import Policy

    def review(prompt):
        if "Type save" in prompt:
            return "save-review"
        owner.append(
            [policy(21, stamp=at("06-06")).model_copy(update={"id": ident(777)})],
            owner.head,
        )
        return "allow"

    s = Session(owner, "orbit", review, at)
    try:
        with pytest.raises(Conflict):
            propose(s, Memory(subject="Atlas", predicate="decision", text="Plain text"))
        saved = next(r for r in owner.rows.values() if r.predicate == "decision")
        assert not Policy(owner.rows).grant(saved, "orbit")
    finally:
        s.close()


@pytest.mark.parametrize("count", [49, 50])
def test_bridge_picker_boundary(tmp_path, capsys, count):
    from punk_records.bridge import UNAVAILABLE, dispatch
    from punk_records.fixture import fact
    from punk_records.query import encode

    v = Vault.create(tmp_path / "data", tmp_path / "owner")
    source, grant = sample()[:2]
    rows = [
        fact(300 + i, f"Day {i}", subject=ident(200 + i), policy_id=grant.id)
        for i in range(count)
    ]
    v.append([source, grant, *rows], v.head)
    answers = iter(["1", "once"] if count == 49 else [])
    session = Session(v, "assistant-demo", lambda _: next(answers), at)
    try:
        raw = encode({"name": "punk_recall", "arguments": request().model_dump()})
        reply = dispatch(session, raw)
        output = capsys.readouterr()
        assert not output.out
        if count == 49:
            assert reply["evidence"][0]["text"] == "Day 0"
            assert not output.err
        else:
            assert reply == UNAVAILABLE
            assert "history" in output.err and "Day" not in output.err
            assert v.receipt_inventory()[0] == 0
    finally:
        session.close()


def test_choices_are_not_derived_from_assistant_text(owner):
    from punk_records.memory import Memory, propose

    prompts = []
    session = Session(owner, "assistant-demo", lambda p: prompts.append(p) or "", at)
    try:
        with pytest.raises(Denied):
            session.recall(
                Recall(subject="Type save", predicate="meeting_day", question="allow?")
            )
        assert prompts.pop().choices == ("once", "details", "repeat")
        before = owner.head
        with pytest.raises(Denied):
            propose(
                session,
                Memory(
                    subject="Type allow", predicate="decision", text="once or repeat"
                ),
            )
        assert prompts.pop().choices == ("save", "save-review")
        assert owner.head == before
    finally:
        session.close()


def test_scoped_ranking(owner):
    from punk_records.memory import Memory, propose

    decisions = iter(["save-review", "allow"] * 3)
    s = Session(owner, "orbit", lambda _: next(decisions))
    try:
        for label, text in (
            ("Atlas", "Ship Monday"),
            ("Atlas", "Database: SQLite"),
            ("Beta", "Database: Postgres"),
        ):
            propose(s, Memory(subject=label, predicate="decision", text=text))
        prompts = []

        def pick(prompt):
            prompts.append(prompt)
            return "1" if len(prompts) == 1 else "once"

        s.review = pick
        answer = s.recall(
            Recall(subject="ATLAS", predicate="decision", question="Which DB?")
        )
        assert answer["evidence"][0]["text"] == "Database: SQLite"
        assert "Postgres" not in prompts[0] and "Beta" not in prompts[0]
        assert "Ship Monday" in prompts[0] and "Ship Monday" not in str(answer)
        with pytest.raises(Denied):
            s.recall(
                Recall(
                    subject="Atlas Europe", predicate="decision", question="Which DB?"
                )
            )
        assert len(prompts) == 2
    finally:
        s.close()


def test_field_inference_requires_whole_question(owner):
    s = Session(owner, "assistant-demo", lambda _: "once", at)
    try:
        q = "Which day is our weekly sync?"
        result = s.recall(Recall(subject="Blue", question=q))
        assert result["evidence"][0]["text"] == "Thursday"
        with pytest.raises(Denied):
            s.recall(Recall(subject="Blue", predicate="reason", question=q))
        with pytest.raises(ValueError):
            Recall(subject="Blue", question="Which day is our weekly sync in Paris?")
    finally:
        s.close()


def test_evidence_budget(owner):
    from punk_records.query import encode

    prompts = []
    session = Session(
        owner, "assistant-demo", lambda p: prompts.append(p) or "repeat", at
    )
    try:
        for invalid in (0, 1025, True, "256"):
            with pytest.raises(ValueError):
                request(max_bytes=invalid)
        exact = len(encode({"evidence": [{"text": "Thursday", "cite": "x" * 36}]}))
        small = request(max_bytes=exact)
        answer = session.recall(small)
        assert session.recall(small) == answer
        assert len(encode({"evidence": answer["evidence"]})) == exact
        assert len(prompts) == 1
        with pytest.raises(Denied):
            session.recall(request(max_bytes=exact - 1))
        assert len(prompts) == 1
        assert session.recall(request())["evidence"][0]["text"] == "Thursday"
        assert len(prompts) == 2
    finally:
        session.close()


def test_private_picker_grants_only_the_selected_fact(owner):
    from punk_records.edit import Proposal, permissions
    from punk_records.memory import review_private
    from punk_records.query import Policy

    def add(i, value, time):
        return Proposal(
            owner.head, ident(i), "decision", "fact", value, at(), "Synthetic source"
        ).accept(owner, lambda: at(time))

    old = add(101, "old", "06-06")
    recent = add(102, "recent", "06-07")
    revoked = add(103, "revoked", "06-08")
    owner.append([permissions(owner, revoked, [], lambda: at("06-09"))], owner.head)
    add(104, "ambiguous a", "06-10")
    add(104, "ambiguous b", "06-11")
    prompts = []

    def choose(prompt):
        prompts.append(prompt)
        return "2" if len(prompts) == 1 else "allow"

    assert review_private(owner, "orbit", choose, lambda: at("06-12"))
    assert prompts[0].choices == ("1", "2")
    assert "1. decision · 'recent'" in prompts[0]
    assert "revoked" not in prompts[0] and "ambiguous" not in prompts[0]
    assert all(x in prompts[1] for x in ("Synthetic source", "orbit", "'old'", old))
    policy = Policy(owner.rows)
    assert policy.grant(owner.rows[old], "orbit")
    assert not policy.grant(owner.rows[recent], "orbit")
    assert not policy.grant(owner.rows[old], "other")
    assert policy.grant(owner.rows[ident(9)], "budget-demo").transform == "ratio"
    assert owner.receipt_inventory()[0] == 0


def test_startup_review_fails_closed(owner):
    from punk_records.edit import Proposal
    from punk_records.memory import review_private

    assert not review_private(owner, "orbit", lambda p: "allow", at)
    Proposal(
        owner.head,
        ident(101),
        "decision",
        "fact",
        "Synthetic",
        at(),
        "Journal",
        valid_until=at("06-08"),
    ).accept(owner, lambda: at("06-06"))
    base = owner.head
    assert not review_private(owner, "orbit", lambda p: "yes", lambda: at("06-07"))
    times = iter([at("06-07"), at("06-08")])
    with pytest.raises(ValueError):
        review_private(owner, "orbit", lambda p: "allow", lambda: next(times))
    assert owner.head == base

    def stale(prompt):
        owner.append(
            [policy(21, stamp=at("06-07")).model_copy(update={"id": ident(777)})],
            owner.head,
        )
        return "allow"

    with pytest.raises(Conflict):
        review_private(owner, "orbit", stale, lambda: at("06-07"))


def test_startup_picker_rejects_indistinguishable_facts(owner):
    from punk_records.edit import Proposal
    from punk_records.memory import review_private

    for i in (101, 102):
        Proposal(
            owner.head, ident(i), "decision", "fact", "Same", at(), "Source"
        ).accept(owner, lambda: at("06-06"))
    base = owner.head
    for choice in ("", "1", "0", "allow"):
        assert not review_private(
            owner, "orbit", lambda _, answer=choice: answer, lambda: at("06-07")
        )
    assert owner.head == base

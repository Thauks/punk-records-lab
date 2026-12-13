"""Equal answers must retain distinct sources when a grant changes."""

import json
import shutil

import pytest

from punk_records.edit import Proposal, permissions
from punk_records.fixture import at, ident
from punk_records.query import Index, approve, trace
from punk_records.vault import Conflict, Denied, Vault, digest


@pytest.mark.privacy
@pytest.mark.recovery
def test_revoke_one_of_two_identical_answers(tmp_path):
    original = Vault.create(tmp_path / "data", tmp_path / "owner")
    ids = []
    for number, name in enumerate(("Amber", "Slate"), 1):
        fact = Proposal(
            original.head,
            ident(number),
            "meeting_day",
            "fact",
            "Saturday",
            at("06-01"),
            name,
            valid_until=at("06-20"),
        ).accept(original, lambda: at("06-01"))
        ids.append(fact)
    amber, slate = ids
    original.append(
        [
            permissions(original, i, ["orbit", "relay"], lambda: at("06-02"))
            for i in ids
        ],
        original.head,
    )
    bundle = tmp_path / "backup"
    original.backup(bundle)
    state = tmp_path / "restored-owner"
    shutil.copytree(original.state, state)
    v = Vault.restore(tmp_path / "restored", state, str(bundle))
    effective, known = at("06-03"), at("06-04")
    idx = Index(v.rows, v.head, v.revisions, at)
    idx.select("orbit", effective, known)
    query = "#" + amber
    preview = idx.packet(query, 128)
    assert preview
    before = v.receipt_inventory()

    def release():
        return approve(v, idx, preview, query, 128, effective, known, "orbit")

    try:
        with pytest.raises(Denied):
            release()
        v.reconcile(original.head)
        v.append([permissions(v, amber, ["relay"], at)], v.head)
        with pytest.raises(Conflict):
            release()
        assert v.receipt_inventory() == before
    finally:
        idx.close()

    fresh = Index(v.rows, v.head, v.revisions, at)
    try:
        fresh.select("orbit", effective, known)
        assert fresh.packet(query, 128) is None
        aliases = set()
        for destination, fact, source in [
            ("orbit", slate, "Slate"),
            ("relay", amber, "Amber"),
        ]:
            fresh.select(destination, effective, known)
            q = "#" + fact
            pkt = fresh.packet(q, 128)
            data = approve(v, fresh, pkt, q, 128, effective, known, destination)
            alias = json.loads(data)["evidence"][0]["cite"]
            assert json.loads(data) == {
                "evidence": [{"text": "Saturday", "cite": alias}]
            }
            receipt = trace(v, alias)
            assert receipt[2] == destination
            assert receipt[4]["packet_sha256"] == digest(data)
            assert receipt[4]["effective"] == effective and receipt[4]["known"] == known
            assert receipt[-1] == [[fact, v.rows[fact].source_id, v.revisions[fact]]]
            assert v.rows[receipt[-1][0][1]].value == source
            aliases.add(alias)
        assert len(aliases) == 2
    finally:
        fresh.close()

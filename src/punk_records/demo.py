"""Isolated synthetic demonstration, no user configuration."""

import shutil
import tempfile
from pathlib import Path

from .edit import permissions
from .fixture import at, ident, sample
from .model import check
from .obsidian import Workspace
from .query import Index, approve, trace
from .vault import Vault


def answers(v: Vault):
    index = Index(v.rows, v.head, v.revisions, at)
    result = []
    for e, k, i in [
        (at(), at(), 2),
        (at("06-02"), at(), 2),
        (at("06-02"), at("06-02"), 1),
    ]:
        index.select("assistant-demo", e, k)
        result.append(index.search("#" + ident(i))[0][1])
    index.close()
    check(result == ["Thursday", "Thursday", "Tuesday"])
    return result


def demo() -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        v = Vault.create(root / "vault", root / "owner")
        rows = sample()
        v.append(rows[:3], v.head)
        print("Created signed encrypted vault. Original meeting day Tuesday.")
        v.append(rows[3:], v.head)
        v.open()
        print("Current, retrospective, then known:", *answers(v))
        idx = Index(v.rows, v.head, v.revisions, at)
        dest = "assistant-demo"
        idx.select(dest)
        check(not idx.packet("rehearsal") and not idx.packet("why"))
        print("Reason withheld. Insufficient approved evidence.")
        citations = {}
        for record, stamp in [(ident(1), at("06-02")), (ident(2), at())]:
            idx.select(dest, stamp, stamp)
            q = "#" + record
            pkt = idx.packet(q)
            print(approve(v, idx, pkt, q, 512, stamp, stamp, dest).decode())
            citations[pkt.refs[0][0]] = [record, ident(20), v.revisions[record]]
        for alias, expected in citations.items():
            check(trace(v, alias)[-1] == [expected])
        print("Both citations verified against local evidence and signed revisions.")
        idx.close()
        view = Workspace(v, root / "notes")
        view.export(view.plan())
        path = next(p for p in view.records.iterdir() if "Thursday" in p.read_text())
        path.write_text(path.read_text().replace("Thursday", "Friday"))
        a = next(iter(view.review()))
        proposal = view.proposal(a, at("06-06"))
        new = view.accept(a, proposal, lambda: at("06-06"))
        v.append(
            [permissions(v, new, ["obsidian", "assistant-two"], lambda: at("06-07"))],
            v.head,
        )
        view.export(view.plan())
        check(not view.review())
        print("Reviewed Friday correction effective June 6. Approved new view.")
        idx = Index(v.rows, v.head, v.revisions, lambda: at("06-08"))
        idx.select("assistant-two")
        print(
            approve(
                v, idx, idx.packet("Friday"), "Friday", 512, None, None, "assistant-two"
            ).decode()
        )
        idx.close()
        v.backup(root / "backup")
        shutil.copytree(v.state, root / "recovery")
        restored = Vault.restore(
            root / "fresh", root / "recovery", str(root / "backup")
        )
        check(restored.rows == v.rows and answers(v) == answers(restored))
        for alias, expected in citations.items():
            check(trace(restored, alias)[-1] == [expected])
        print("Restore verified. All", len(v.rows), "records and three answers match.")

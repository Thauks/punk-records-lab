"""Measure equal synthetic content across different signed history depths."""

import json
import platform
import shutil
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch

import punk_records.vault as storage
from punk_records.fixture import at, fact, ident, sample
from punk_records.query import Index
from punk_records.vault import Vault


def measure(transactions: int) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        v = Vault.create(root / "data", root / "keys")
        v.append(sample(), v.head)
        rows = [
            fact(
                i,
                "atlas " + ("x" * 300 if i < 199 else "ok"),
                subject=ident(i),
                predicate="archive",
                policy_id=ident(21),
            )
            for i in range(100, 200)
        ]
        size = len(rows) // transactions
        for start in range(0, len(rows), size):
            v.append(rows[start : start + size], v.head)
        v.backup(root / "copy")
        shutil.copytree(v.state, root / "owner")
        start = perf_counter()
        recovered = Vault.restore(root / "fresh", root / "owner", str(root / "copy"))
        restore = perf_counter() - start
        assert v.rows == recovered.rows and v.revisions == recovered.revisions
        elapsed = {}
        calls = {}
        original = storage.run

        def timed(*args, **kw):
            kind = "other"
            if args[0] == "git":
                if "verify-commit" in args:
                    kind = "signatures"
                elif "ls-tree" in args:
                    kind = "trees"
                elif "cat-file" in args:
                    kind = "blobs"
            elif args[:2] == ("age", "-d"):
                kind = "decrypt"
            start = perf_counter()
            result = original(*args, **kw)
            elapsed[kind] = elapsed.get(kind, 0) + perf_counter() - start
            calls[kind] = calls.get(kind, 0) + 1
            return result

        with patch.object(storage, "run", timed):
            start = perf_counter()
            opened = Vault(v.path, v.state).open()
            idx = Index(opened.rows, opened.head, opened.revisions, at)
            idx.select("assistant-demo")
            cold = perf_counter() - start
        try:
            assert idx.search("meeting day") == [(ident(2), "Thursday")]
            times = []
            for _ in range(100):
                start = perf_counter()
                pkt = idx.packet("atlas", 128)
                times.append(1000 * (perf_counter() - start))
                assert pkt and [i for _, i in pkt.refs] == [ident(199)]
                assert opened.rows[ident(199)].source_id == ident(20)
            return {
                "transactions": transactions,
                "cold_s": cold,
                "restore_s": restore,
                "warm_p50_ms": median(times),
                "warm_p95_ms": sorted(times)[94],
                "calls": calls,
                "stage_s": elapsed,
            }
        finally:
            idx.close()


if __name__ == "__main__":
    print(
        json.dumps([platform.system(), platform.machine(), platform.python_version()]),
        flush=True,
    )
    for count in (1, 10, 100):
        print(json.dumps(measure(count)), flush=True)

"""Offline evidence retrieval benchmark, without model inference."""

import argparse
import json
import platform
import random
import resource
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter as timer

from punk_records.fixture import at, fact, ident, sample
from punk_records.query import Index, encode
from punk_records.vault import Vault


def fixture(n: int, seed: int):
    rows = sample()
    for j in range(20):
        a = 100 + 5 * j

        def item(i, value, **kw):
            return fact(i, value, subject=ident(i), policy_id=ident(21), **kw)

        rows.extend(
            [
                item(a, f"old{j}"),
                fact(
                    a + 1,
                    f"new{j} pair{j}",
                    subject=ident(a),
                    policy_id=ident(21),
                    supersedes=ident(a),
                    valid_from=at("06-01"),
                    recorded_at=at("06-04"),
                ),
                item(a + 2, f"cross{j} pair{j}"),
                fact(a + 3, f"new{j} pair{j}", subject=ident(a + 3)),
            ]
        )
    rng = random.Random(seed)
    while len(rows) < n:
        i = len(rows) + 500
        rows.append(
            fact(
                i,
                f"archive {rng.randrange(500)}",
                subject=ident(i),
                policy_id=ident(21),
            )
        )
    return rows


def cases():
    for j in range(20):
        a = 100 + j * 5
        old, new, cross = map(ident, (a, a + 1, a + 2))
        yield "exact", "#" + cross, [cross]
        yield "text", f"cross{j}", [cross]
        yield "correction", f"new{j}", [new]
        yield "historical", f"old{j}", [old]
        yield "cross", f"pair{j}", [new, cross]
        yield "absent", f"unknown{j}", []


def warm(v):
    idx = Index(v.rows, v.head, v.revisions, at)
    samples = []
    classes = {}
    for label in ("exact", "text", "correction", "cross", "absent", "historical"):
        t = timer()
        idx.select("assistant-demo", at("05-10") if label == "historical" else at())
        projection = timer() - t
        visible = dict(idx.db.execute("SELECT id,body FROM visible"))
        history = [
            r.id
            for r in v.rows.values()
            if idx.policy.grant(r, "assistant-demo")
            and r.status == "confirmed"
            and r.recorded_at <= (at("05-10") if label == "historical" else at())
        ]

        def size(items):
            return len(
                encode(
                    {
                        "evidence": [
                            {"text": v.rows[i].value, "cite": ident(999)} for i in items
                        ]
                    }
                )
            )

        assert set(visible) <= set(history)
        rolling = history[-10:]
        required = rolling_hits = 0
        group = []
        for kind, q, ids in cases():
            if label != kind:
                continue
            required += len(ids)
            rolling_hits += len(set(ids) & set(rolling))
            start = timer()
            hits = [i for i, _ in idx.search(q)[:10]]
            mid = timer()
            pkt = idx.packet(q, 512)
            stop = timer()
            assert set(hits) == set(ids)
            assert {i for _, i in pkt.refs} == set(ids) if pkt else not ids
            assert all(v.rows[i].source_id in v.rows for i in hits)
            samples.append((stop - mid) * 1000)
            group.append(((mid - start) * 1000, len(pkt.data) if pkt else 0))
        classes[label] = {
            "queries": len(group),
            "projection_s": projection,
            "lookup_ms": statistics.mean(x for x, _ in group),
            "packet_bytes": sum(y for _, y in group),
            "all_history_bytes": size(history),
            "rolling_bytes": size(rolling),
            "rolling_hits": rolling_hits,
            "required_hits": required,
        }
    idx.close()
    return {
        "p50_ms": statistics.median(samples),
        "p95_ms": sorted(samples)[113],
        "classes": classes,
    }


def size_run(n, seed):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        v = Vault.create(root / "data", root / "state")
        rows = fixture(n, seed)
        start = timer()
        v.append(rows[:-1], v.head)
        bulk = timer()
        v.append(rows[-1:], v.head)
        one = timer()
        v.backup(root / "backup")
        t = timer()
        other = Vault.restore(root / "restored", v.state, str(root / "backup"))
        restore = timer() - t
        assert v.rows == other.rows and v.revisions == other.revisions
        cold = [
            json.loads(
                subprocess.check_output(
                    [sys.executable, "-m", "benchmarks.run", "--open", str(root)]
                )
            )
            for _ in range(3)
        ]
        return dict(
            n=n,
            bulk_s=bulk - start,
            single_s=one - bulk,
            restore_s=restore,
            cold=cold,
            batches=len(v.files),
            cipher_bytes=sum(
                int(line.split()[3])
                for line in v.git("ls-tree", "-rl", v.head).splitlines()
            ),
            git_bytes=sum(p.stat().st_size for p in v.path.rglob("*") if p.is_file()),
            **warm(other),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--sizes", type=int, nargs="+", default=[100, 1000, 10000, 100000]
    )
    parser.add_argument("--open", type=Path)
    args = parser.parse_args()
    if args.open:
        t = timer()
        v = Vault(args.open / "data", args.open / "state").open()
        idx = Index(v.rows, v.head, v.revisions, at)
        idx.select("assistant-demo")
        print(
            json.dumps(
                [timer() - t, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss]
            )
        )
    else:
        print(
            json.dumps(
                [
                    platform.system(),
                    platform.release(),
                    platform.machine(),
                    platform.python_version(),
                    args.seed,
                ]
            ),
            flush=True,
        )
        for n in args.sizes:
            print(json.dumps(size_run(n, args.seed)), flush=True)

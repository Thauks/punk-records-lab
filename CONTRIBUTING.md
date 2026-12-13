# Contributing

Start with [AGENTS.md](AGENTS.md). Install the [native prerequisites](README.md#run-the-demo)
and use a fresh Python environment. Keep temporary vaults outside checkouts.
Use fictional data, disposable keys and local remotes only. Never publish
private logs, exports or credentials. Follow [SECURITY.md](SECURITY.md).

Punk Records uses the [Apache License 2.0](LICENSE). Submit only material
you have the right to contribute under those terms. Preserve applicable
third-party notices.

## Keep the change small

Branch from current `develop` using `fix/<issue>-<slug>`, `feat/<issue>-<slug>`
or `docs/<issue>-<slug>`. Keep one purpose per PR. Prefer removing or reusing
code to adding another implementation. Explain the alternative considered,
migration impact and rollback. Keep runtime dependencies minimal and distinguish
development tools from optional integrations.

| If you change | Check and update as needed |
| --- | --- |
| CLI, installation, output or demo | [Human README](README.md), [owner guide](docs/owner-guide.md), [demo](examples/synthetic-vault/README.md) |
| Assistant tools, scope or results | [AI README](README.ai.md), [skill](skills/punk-records/SKILL.md), [bridge guide](docs/conversation.md), two-session exercise |
| Trust, custody, recovery or permissions | [Security](SECURITY.md), [decisions](docs/decisions/001.md), denial and recovery tests |
| Records, serialization or compatibility | Schema, fixtures, upgrade and restore tests, migration instructions |
| Retrieval or performance | [Evaluation](docs/test.md), intent, depth and scale benchmarks |
| Dependencies or development workflow | Dependency rationale, install steps, CI and agent instructions |

## Local checks

Run from the repository root. Stage new Markdown files before the link check.
The suite disables Python sockets. Git subprocesses use synthetic local remotes.
Use OS network isolation for stronger assurance.

```sh
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
python -m pip check
ruff format --check .
ruff check .
vulture src tests tools benchmarks examples --min-confidence 100
python -m pytest -q
punk-records demo
python -m benchmarks.intent | diff -u docs/results/intent.txt -
python -m benchmarks.run --seed 42 --sizes 100 10000
```

Review differences before changing the intent snapshot. For trust changes
also run `python -m pytest -q -m "privacy or recovery"`. For bridge changes
run the [two-session check](docs/conversation.md) in a separate environment.
For performance changes and releases run `python -m benchmarks.depth` and
`python -m benchmarks.run --seed 42 --sizes 100 1000 10000 100000`.

After an intentional format change regenerate and review the schema.

```sh
python -c 'import json; from punk_records.model import Record; print(json.dumps(Record.model_json_schema(), indent=2))' > schemas/record.json
```

## What CI checks

[Acceptance](.github/workflows/test.yml) checks Python 3.12 and 3.14, the
synthetic demo, bridge, intent snapshot and the existing 500 ms warm p95
target at 10,000 records. Documentation tests inspect tracked local Markdown
links and simple heading anchors, fenced JSON, CLI arguments, matching
evidence, tool fields and selected demo output. They never run shell snippets
from Markdown. Read the prose and verify external references yourself.

Ruff limits new runtime functions to complexity 10. Existing ceilings are
29 for cli.run_action and 11 for model.validate. Lower them when simplifying
those functions. Vulture checks its highest-confidence findings. Identical
runtime function bodies of at least ten statements are flagged. Review
shorter or near-duplicate code manually. Common private filenames are rejected
even when force-added. This cannot detect all secrets or protect data already
pushed. Inspect the staged diff before pushing.

## Review and promotion

Use the [PR template](.github/pull_request_template.md) and complete its
checklist after reviewing the diff. [Review evidence](.github/workflows/review.yml)
checks PRs and description edits. Explain dependency impact for manifest
changes. For runtime changes without corresponding edits, include
`Tests unchanged because …` under Verification or `Docs unchanged because …`
under Documentation. Give concrete reasons. Avoid unrelated edits to satisfy CI.

Send topic PRs to `develop`. Review the combined diff and run the checks
again before opening a PR from this repository's `develop` to `main`.
Require passing checks for the current head and independent review of trust
changes. Record failures, skipped checks and unresolved risks. A checked box
does not prove correctness. Branch protection is configured separately.

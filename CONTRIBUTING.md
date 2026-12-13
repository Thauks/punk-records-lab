# Contributing

Start with AGENTS.md. Install the native prerequisites in README.md, then use
a fresh Python environment from the checkout root.

```sh
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation -e .
ruff format --check .
ruff check .
python -m pytest -q
python -m pytest -q -m "privacy or recovery"
punk-records demo
python -m benchmarks.intent | diff -u docs/results/intent.txt -
python -m benchmarks.run --seed 42 --sizes 100 1000 10000 100000
```

After an intentional format change regenerate and review the schema.

```sh
python -c 'import json; from punk_records.model import Record; print(json.dumps(Record.model_json_schema(), indent=2))' > schemas/record.json
```

Use private temporary directories outside the checkout. Tests disable Python
sockets. Git subprocesses use only local synthetic remotes in the suite.
Run under OS network isolation for stronger assurance. Submit only synthetic
evidence, with clear failure cases, migration implications and test results.

Review intent differences before refreshing the snapshot. For equal content
across transaction counts use `python -m benchmarks.depth`. For bridge changes
also run the [two-session check](docs/conversation.md) in a separate environment.
Branch from current develop as `fix/<issue>-<slug>` or `feat/<issue>-<slug>`.
Send scoped PRs to develop with tests. Review the integrated develop-to-main PR
after CI and document outstanding manual checks before a release.

# Implementation guide

Start with the [architecture](architecture.md) for current behavior and
[acceptance tests](test.md) for what has been demonstrated. The
[original engineering brief](https://github.com/Thauks/punk-records-lab/blob/d43e0f62d58073cac09c3853bd62957c99ab9e66/docs/implementation.md)
preserves the proposed design for historical reference.

| Change | Start here |
| --- | --- |
| Record format and time | [Record and resolver](../src/punk_records/model.py), [generated schema](../schemas/record.json), [synthetic examples](../src/punk_records/fixture.py) |
| Signed history, sync and recovery | [Vault](../src/punk_records/vault.py), [format decisions](decisions/001.md) |
| Eligibility and disclosure | [Policy, index and approval](../src/punk_records/query.py) |
| Corrections and permissions | [Shared edit path](../src/punk_records/edit.py) |
| Owner workflows | [CLI](../src/punk_records/cli.py), [Markdown](../src/punk_records/obsidian.py), [owner guide](owner-guide.md) |
| Assistant workflows | [Recall](../src/punk_records/recall.py), [proposals](../src/punk_records/memory.py), [client boundary](decisions/002.md) |

Follow the [contributor checks](../CONTRIBUTING.md) and keep format,
trust and dependency changes in the [decision index](../llm/decisions.md).

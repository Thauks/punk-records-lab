# Synthetic meeting calendar

Follow the [demo setup](../../README.md#run-the-demo) and run `punk-records demo`.
The [fixture](../../src/punk_records/fixture.py) uses fictional records,
temporary keys and fresh citation aliases. The demo needs no personal vault,
key provider or assistant.

The demo checks three answers after recovery. The [six expected values](expected.json)
belong to a separate [time-resolution test](../../tests/test_model.py) that
also checks the boundaries of the correction.

Here are selected lines with one citation abbreviated.

```text
Current, retrospective, then known: Thursday Thursday Tuesday
Reason withheld. Insufficient approved evidence.
{"evidence":[{"text":"Thursday","cite":"<opaque alias>"}]}
Both citations verified against local evidence and signed revisions.
Reviewed Friday correction effective June 6. Approved new view.
Restore verified. All 19 records and three answers match.
```

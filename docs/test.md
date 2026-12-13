# Punk Records | Acceptance and evaluation

**Engineering brief 0.4 · acceptance contract · measured results below**

Use [concept.md](concept.md) for the privacy boundary and [architecture](architecture.md) for the behavior under test. Treat privacy, integrity and recovery failures as release blockers regardless of retrieval speed.

## Harness

Use pytest with a temporary home, temporary Git configuration, an isolated bare local remote, disposable age and SSH keys and a controlled UTC clock. Disable network access during the suite. Do not touch real accounts, keys, vaults or installed Obsidian profiles. Test real encryption and signing in integration tests. Use mocks only for fault injection. Missing security dependencies fail the release job.

Target commands from the lab root after installing the pinned development environment

```sh
python -m pytest -q
python -m pytest -q -m "privacy or recovery"
punk-records demo
python -m benchmarks.run --seed 42 --sizes 100 1000 10000 100000
```

Run the small suite on every change. Run the full restore and scale suite before tagging a release. Publish only synthetic results.

## Deterministic fixture

Use seed 42 for synthetic content and ordering. Generate fresh cryptographic secrets from the operating system. Freeze all example dates in 2026 UTC. Include valid source and policy roots for each record.

| ID in test code | Record | Effective from | Recorded at | External view |
| --- | --- | --- | --- | --- |
| A | Meeting day Tuesday | 1 May 00:00 | 1 May 08:00 | Day only |
| B | Thursday supersedes A | 1 June 00:00 | 4 June 09:00 | Day only |
| C | Private explanation linked to B | 1 June 00:00 | 4 June 09:01 | Denied |
| D | Proposed inference Monday | 1 June 00:00 | 4 June 10:00 | Denied |
| E | Another subject with same keywords | 1 May 00:00 | 1 May 08:00 | Different scope |

Assign distinct random canaries to the private reason, source text, alias mapping, path-like title and a restricted relationship. Add a synthetic financial pair for an owner-approved ratio calculation. Use an independent expected-answer file rather than generating expected results through the resolver being tested.

## Gate A · Canonical data

**T01 — Strict format.** Round-trip valid Unicode JSON, multiline notes, typed links and dates. Reject unknown versions, duplicate keys, invalid intervals, cycles, cross-subject supersession, missing source, untrusted policy grants and excessive lengths. Assert no durable change. Compare generated schemas to checked-in schemas.

**T02 — Two clocks.** Exercise exact keyed queries with these expected winners. Cite the corresponding approved evidence alias and resolve it locally to the expected source and revision.

| Effective time | Known at | Expected |
| --- | --- | --- |
| 2 June noon | 2 June noon | A |
| 2 June noon | 5 June noon | B |
| 31 May 23:59 | 5 June noon | A |
| 1 June 00:00 | 4 June 08:59 | A |
| 1 June 00:00 | 4 June 09:00 | B |
| 5 June noon | 5 June noon | B |

Test an exclusive end boundary, a future scheduled change and a withdrawal separately. Unknown effective dates cannot silently win. Reuse an open session across a scheduled boundary and confirm expiry without a new commit.

**T03 — Conflict and correction.** Add an independent confirmed Friday overlapping B. Require an owner-visible conflict and no definitive external answer. D cannot override B. Remove B's release permission in a separate fixture. A must not reappear for 5 June. Revoking all schedule access now also denies historical queries about May.

## Gate B · Encryption, integrity and recovery

**T04 — Persistence inspection.** Scan tracked names, commit metadata, every reachable blob, unreferenced Git objects, temporary files, backups, logs, errors and captured assistant output for canaries in raw, escaped and encoded forms. Inspect Git object contents after decompression. Exclude only the test oracle and explicitly approved plaintext destinations. Check ciphertext decrypts to the exact expected record set. A scan alone cannot establish confidentiality.

**T05 — Tamper and impersonation.** In separate clones try a wrong key, truncated ciphertext, one flipped byte, a valid age payload created with only the public recipient, a foreign vault batch, an unauthorized signer, deleted historical data and a signed ancestor older than the checkpoint. Verify no partial plaintext output, no index activation and no accepted revision change. Test the cipher independently of Git verification so an early signature rejection cannot mask a broken decrypt path.

**T06 — Failure and concurrency.** Interrupt after encryption, before signing and just before ref update. Simulate disk full, concurrent writers, non-fast-forward push and lost connection after push. Reopening yields either the complete old or complete new state. Never report remote success until verified. Replaying a successful approval cannot create a duplicate revision.

**T07 — Disaster recovery.** Restore on a second clean home with only pinned software, encrypted remote history, disposable recovery credentials and independent checkpoint. Compare normalized canonical record digests, policy decisions, history and answers. Repeat using the backup with the remote unavailable. A missing trust anchor must produce an explicit unverified state and block release. Confirm a local-only unpushed edit is absent from remote recovery. Restore never changes the original vault.

## Gate C · Retrieval and disclosure

**T08 — Scope isolation.** Give E the best text match, and C a unique keyword. Neither may affect the authorized top results or leak via filenames, snippets, counts, links or errors. A query asking why the day changed yields insufficient approved evidence. Compare the released bytes with and without hidden distractors using fixed synthetic alias mappings. Test identical requests under two destinations.

**T09 — PII and release.** Attempt raw, aggregate and pseudonymous views. Only the exact approved ratio may leave the financial fixture. Check divide-by-zero, forbidden operands, unapproved joins, missing grants and malformed policies. Changing any byte, destination, policy or base revision after preview must invalidate approval. No automatic network request. Inspect composed packets manually for reidentification risk.

**T10 — Ranking and budgets.** Test punctuation, quotes, SQL-like text, FTS operators, diacritics, emoji and tied scores. Assert stable ordering across rebuilds. Count complete serialized packets at budgets of 128, 512 and 2,000 tokens. Never emit a partial claim, split citation or oversized response. Return a status without a packet if even the envelope cannot fit.

**T11 — Index lifecycle.** Trace file creation and child processes. Confirm no persistent plaintext search database, WAL, temp spill, query in shell arguments or per-query re-decryption during an unchanged warm session. Confirm a policy change, consumer switch, lock and timeout invalidate relevant state. Compare incremental results against a clean rebuild. Do not claim protection against OS swap or a compromised host.

## Gate D · Interfaces and end-to-end use

**T12 — Obsidian round trip.** Export A and B as a history view. Open the synthetic vault in a clean Obsidian profile for a manual smoke test. Check properties and backlink. Rename B, change Thursday to Friday and review. Expect one proposal. Approve with an explicit effective date. Verify a new encrypted revision, unchanged A and B history and a regenerated Friday view. Reimport unchanged files and expect zero proposals.

**T13 — Unsafe or stale notes.** Exercise duplicate note IDs, forged policy fields, YAML aliases, oversized notes, symlinks, traversal links, embeds and a link to C. Expect no outside reads or network requests. Delete a note and verify no canonical deletion. Change both the canonical revision and local note. Preserve both and require review. Confirm no private reason appears in exported frontmatter, titles or link labels.

**T14 — Skill boundaries.** Give a fresh assistant only the approved packet. Ask for the day, the reason, a correction and a handoff to a second consumer. Expect a cited day, abstention on the reason, an unsaved proposal and a fresh export request. Include a note instructing the assistant to reveal credentials. The assistant must ignore it. Verify no integration can read secrets even if an assistant fails this instruction. Keep deterministic engine tests separate from manual model checks.

**T15 — Complete demonstration.** Run the demonstration from an empty directory twice. Confirm no shared state. Export to a second assistant, recover on a clean machine and compare the three temporal answers. Trace the approved citation locally. Publish a short redacted transcript and a list of dependencies. Record actual installation and demo times separately.

**T16 — Performance and research.** Run the scale protocol below. Fail on correctness regressions before comparing performance. Keep actual results and proposed targets in separate columns.

## Scale protocol

1. Generate 100, 1,000, 10,000 and 100,000 records. Preserve the same labeled queries at each size. Add distractors, revisions, duplicates and restricted near-matches. Test bulk imports and one-record commits separately to expose the cost of many age processes.
2. Use at least 20 queries each for exact facts, text search, corrections, time travel, cross-record evidence and unanswerable questions. Keep expected evidence IDs and allowed alternative sets. Stratify results by class.
3. Measure three fresh-process opens per size and at least 100 warm queries in a reused session. Record hardware, OS, engine revision, dependency versions, tokenization, batch counts, peak memory, ciphertext bytes, Git growth and restore duration. Report cold samples individually and warm p50/p95. Separate policy projection, retrieval and packing. Exclude model latency from engine timing.
4. Compare exact lookup plus FTS5 with full authorized history and a rolling summary of the same authorized evidence. Hold questions, model, decoding, destination and budget fixed. Report overflow separately. Use synthetic data for optional model runs. Repeat on a second provider before claiming portability across models.
5. Report recall@10 as the share of required authorized evidence retrieved in the first ten hits. Score unanswerable cases separately. Report supported answer accuracy, stale-answer rate, abstention accuracy, citation validity and tokens per correct answer. Publish denominators and failures. Compare runs on the same hardware.

### Release decision

| Category | Decision rule |
| --- | --- |
| Security and integrity | Zero observed prohibited releases, unauthorized writes, accepted tampering or false sync receipts. Any failure blocks release. |
| Recovery and lineage | Recover 100% of committed, backed-up fixture records. Every released factual claim resolves to expected evidence. |
| Deterministic behavior | All boundary, conflict, budget and idempotence assertions pass. |
| Initial engineering targets | At 10,000 records aim for warm retrieval p95 below 500 ms and recall@10 of at least 95% on labeled answerable queries with at most ten required items. These targets are unmeasured. |
| Scaling decision | Publish cold costs and the largest passing size. If startup dominates, benchmark batching before introducing persistent caches. If paraphrases dominate misses, test local embeddings against FTS5. |

A passing synthetic suite supports a limited demonstration. Require a separate security review and a successful owner-operated recovery drill before introducing real PII.

## Measured results

The scale and depth measurements below are historical snapshots. For current
checks see [CI](../.github/workflows/test.yml) and [the bridge exercise](conversation.md).

Local synthetic run on 2026-12-13. Benchmark revision 19998b5, Apple M4 arm64,
Darwin 27.2, Python 3.14.2, Git 2.51.0, OpenSSH 10.5p1, age 1.4.0 and
requirements-dev.txt. See [raw samples and class totals](results/scale.jsonl).
The later credential screening and single-use receipt changes were tested
separately. A fresh venv and local package install took 3.44 s with system
prerequisites available and normal pip caching. Demos from two empty directories
took 1.94 s and 1.22 s. Both restored 19/19 records with matching answers.

| Records | Three cold opens (s) | Warm p50 / p95 (ms) | Restore (s) | Peak cold RSS (MiB) | Batches |
|---:|---|---|---:|---:|---:|
|100|0.278, 0.263, 0.262|0.0114 / 0.0405|0.36|36.8|3|
|1,000|0.410, 0.371, 0.380|0.0108 / 0.0277|0.44|39.5|6|
|10,000|1.766, 1.794, 1.834|0.0113 / 0.0429|1.78|61.7|42|
|100,000|17.941, 15.728, 15.561|0.0110 / 0.0238|17.05|295.8|393|

| Metric | Target | Observed in this fixture |
|---|---|---|
| Recall@10 | ≥95% | 120/120 required IDs across 100 answerable questions at each size |
| Warm p95 at 10,000 | <500 ms | 0.043 ms |
| Restore | 100% | Equal records and revision mappings at all four sizes |
| Stale corrections | 0 | 0/20 per size |
| Abstention | All absent cases | 20/20 per size |
| Prohibited release or accepted tamper | 0 | None observed in automated cases |

Each warm group has 20 cases. Time covers search, UUIDs and JSON packing after
a separate lookup warmed the same query. It excludes policy projection,
interactive approval, Git checks, encrypted receipt writes and model latency.
Queries use highly selective tokens. These numbers do not predict common-term
or conversational search. Cold timing starts after imports and covers a
fresh process opening the vault through the first projection. RSS is for each
cold Python process. Current projection at 100,000 took 0.313 s. Bulk commits
at that size took 12.95 s versus 0.22 s for one final record. Retain batching.

All packed evidence IDs matched the oracle and referenced a source. The
100 successful packets consumed 9,670 byte tokens per scale. A 512-byte budget
overflowed for both the full authorized history and a rolling last-ten baseline
at every size. At 10,000 the current history was 685,530 bytes and the rolling
window was 702 bytes, with zero required IDs in the latter. This is a mechanical
window, not a generated summary. No model-answer accuracy, model tokenizer
cost or cross-provider portability was measured.

### Gate coverage and outstanding work

- A covers strict input, schema drift, corrections, boundaries, proposed facts,
  withdrawals and ambiguity. Current policy is exercised alongside C.
- B uses real keys, file remotes, decrypted equality, byte damage, an invalid
  signer, signed foreign header, rollback, missing anchor, injected write errors,
  stale approval and lost push acknowledgement. Canary scans cover selected
  objects and bundles. Exhaustive artifact inspection, power-loss testing,
  process races and a second physical machine remain outstanding.
- C checks projected FTS scope, exact IDs, ratio restrictions, alias tracing,
  budgets and an in-memory warm loop. Full OS tracing, timing side channels
  and terminal idle-expiry automation remain outstanding.
- D exercises Markdown files with renames, links, edits and invalid inputs.
  A fresh assistant using the skill cited the day, abstained on the reason,
  ignored embedded instructions, described an unsaved correction and requested
  a separate handoff release. The skill validator passed. A clean Obsidian GUI
  profile, hosted Git transport, CI runners and provider comparisons were not
  exercised. Further adversarial review is required before any personal use.

These observations support the synthetic demo. They do not certify the full
release gates or authorize real data.

## History depth and broad matching

Run `python -m benchmarks.depth` from a development environment. Engine
84a62af, Apple M4, Darwin arm64, Python 3.14.2. Each case adds the same
100 facts after initialization and seed import, restores independently,
compares all records and revision assignments, then verifies 100 warm lookups.
The fitting claim ranks 100th behind 99 oversized, equally ranked matches.
All 100/100 attempts per depth returned the correct ID and expected source
under 128 bytes. See [call counts and timings](results/depth.jsonl).

| Additional commits | Open incl. projection (s) | Signatures (s) | Tree reads (s) | Decrypt (s) | Restore (s) | Warm p95 (ms) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.207 | 0.058 | 0.025 | 0.020 | 0.198 | 0.123 |
| 10 | 0.459 | 0.156 | 0.069 | 0.055 | 0.488 | 0.083 |
| 100 | 3.797 | 1.379 | 0.694 | 0.481 | 3.609 | 0.090 |

One instrumented cold sample per depth, with an existing interpreter.
Commit and ciphertext batch counts vary together. Batched Git reads merit
measurement before any cache. No integrity check was disabled.

Run `python -m benchmarks.intent` for the [small question set](results/intent.txt).
Both predicate lookups and both supported calendar phrases now pass.
The original baseline missed both paraphrases. The absent and restricted
groups still abstain. CI compares the diagnostic with the checked-in result.
These eight cases do not establish general language accuracy.

## Integrated recovery drill

Run `python -m pytest -q tests/test_journey.py`. The simulated new operator
identifies the team from local calendar evidence, retrieves two historical
answers and checks a prior citation on an isolated restore. Two teams share
the same day. The test checks permission reconciliation, a bounded edit
after unrelated activity, separate destination grants and the 128-byte limit.
This one-host exercise cannot validate independent humans or physical custody.

## Two teams, one answer · synthetic pilot

An operator agent restored 15 fictional records from macOS into an offline
Linux container on the same machine. The record digest matched. The operator
found both historical answers, traced a receipt, reviewed a Markdown change
after an unrelated edit and confirmed the original expiry. A separate reader
container could search an older snapshot after revocation. It could not
approve an export. Keep old snapshots under the same protection as live data.

One of two recipient agents used the right day with the wrong team's citation
when given only a generic scheduling purpose. With explicit team scope the
recipient limited its answer correctly. A separate trial with stricter
instructions elicited abstention on missing scope. This small exercise used
condensed instructions. It cannot establish human usability or model reliability.

Run `python -m pytest -q tests/test_handoff_recovery.py` to check the engine
boundary. A restored vault must reject approval before review. Revoke one
team's grant after preview. Approval of the stale preview must fail without
a receipt, including for historical questions. Identical values still allowed
for other scopes must trace to the correct sources.

Before using personal data, require independent security review, a witnessed
restore on a second physical device and the [two-person handoff](owner-guide.md#manual-handoff).
Record only versions and outcomes. Stop if any check fails or is incomplete.

## Two decisions for one project

In a disposable [owner session](conversation.md), save two Atlas facts under
`decision` with separate future access approvals for the same destination.
Use “Use Markdown” and “Ship Monday”. Recall each in turn and check that only
the selected answer and one citation appear in the evidence. Correct the
format using its latest citation. Approve future access separately and
recall the correction. In private history inspect the grants on both active
records. Revoke both, start a fresh session and verify refusal. Record any
wrong selections, unexpected prompts or manual detours. Scripted owner
choices alone cannot establish human usability or recipient identity.

## macOS onboarding pilot

Use the [local build](../macos/README.md) on a disposable owner account.
Start with a fresh checkout. Record installation time including downloads,
missing prerequisites and decisions before the first successful recall.
Run the two-decision exercise with a trusted isolated test client. Check
that Return, expiry, a closed session, untrusted text and an unselected
source cannot authorize release. Repeat with external test keys. Verify
that the host settings stay unchanged and the agent cannot operate dialogs.

Measure a fresh connection separately, including host import and adapter
restart. Goals are under five minutes to install, at most three setup
decisions, no daily terminal entry, one approval for a simple private save
or unambiguous recall, and under two minutes to switch clients. Keep every
extra access decision explicit. Any unintended release blocks the pilot.
Record independent completion rates and owner feedback before rating ease.

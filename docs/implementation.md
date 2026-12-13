# Punk Records | Implementation

**Engineering brief 0.4 · instructions for the implementation agent**

Read [concept.md](concept.md) and [test.md](test.md) before editing. Implement only in the public lab using synthetic fixtures. Do not initialize, populate or push the personal vault as part of development. Respect repository instructions. Keep a short decision record for changes to the format, trust boundary or dependency set.

## 1. Establish a runnable contract

Use Python 3.12+, a src layout, pyproject.toml, a locked environment and pytest. Provide the console entry point `punk-records`. Verify SQLite FTS5, Git signing support and a compatible age executable with a synthetic self-test. Pin the tested versions and document a clean installation. Use the standard library for subprocesses, SQLite, JSON and hashing. Prefer Pydantic v2 for strict validation and schema generation, safe YAML parsing for Obsidian and a pinned tokenizer for measured budgets. Never implement cryptography.

| Path in the lab | Owns |
| --- | --- |
| src/punk_records/model.py | Immutable records, strict schemas, timestamps and link invariants |
| vault.py | age adapter, encrypted batches, atomic writes and resource limits |
| history.py | Trusted revisions, optimistic concurrency, sync and restore |
| query.py | In-memory indexes, temporal resolution, ranking and packing |
| policy.py | Destination projection, transformations and final release checks |
| obsidian.py | Scoped export, baseline comparison and proposed changes |
| cli.py | Argument parsing, trusted prompts, redacted errors and receipts |
| skills/punk-records/SKILL.md | Assistant workflow using released packets only |
| schemas/, examples/, tests/, benchmarks/ | Generated schemas, synthetic fixtures, acceptance tests and timings |

Keep domain logic independent of Git, CLI and model providers. Inject a clock and ID generator for tests. Generate JSON Schema from the models and fail CI on drift. Add directories when used. No parallel rules engine in the skill.

### Canonical record

The following plaintext exists inside the trusted process. Only synthetic examples may appear in the lab. Use opaque random UUIDs in real vaults.

```json
{
  "schema_version": 1,
  "id": "00000000-0000-4000-8000-000000000002",
  "kind": "fact",
  "subject": "00000000-0000-4000-8000-000000000010",
  "predicate": "meeting_day",
  "value": "Thursday",
  "valid_from": "2026-06-01T00:00:00Z",
  "valid_until": null,
  "recorded_at": "2026-06-04T09:00:00Z",
  "source_id": "00000000-0000-4000-8000-000000000020",
  "assertion": "user",
  "status": "confirmed",
  "supersedes": "00000000-0000-4000-8000-000000000001",
  "links": [],
  "policy_id": "00000000-0000-4000-8000-000000000021"
}
```

- Support fact, note, source and policy records. A decision or preference is a note or fact with an appropriate predicate. Use typed links for relationships. A note stores a Markdown string. A source stores an origin type, owner-approved excerpt or digest and capture time. Only source and policy roots may omit a source reference. Bootstrap with an immutable local deny-by-default rule.
- Reject unknown fields, duplicate JSON keys, nonfinite numbers, unsupported versions, naive times, inverted intervals and dangling references. Derive recording time locally at acceptance. Preserve effective dates separately. Validate all references after loading the batch. Reject supersession cycles and cross-subject or cross-predicate replacements.
- Support user, import and model assertions. Model inferences enter as proposed. Only reviewed confirmed records can answer factual questions. A withdrawal is a linked revision with status withdrawn and no answer value. Unknown effective dates stay unresolved. Never substitute the recording time silently.
- Represent policy grants as exact destination, allowed fields and named transformation. No executable expressions. For the demo permit meeting_day values only for assistant-demo and the local Obsidian view. Keep sources, reasons and internal IDs private. Policy changes require a separate owner action. Apply latest grants and revocations to all revisions including old snapshots. Never let imported fields relax them.

**Gate A** — T01–T03. The pure resolver runs without keys, network, Git or an LLM.

## 2. Persist a trusted revision

1. Initialize a synthetic vault with a separate age X25519 recipient and SSH signing key. Pin the recipient, authorized signing fingerprint and vault ID outside the repository. Keep the identity and signing secret apart from the data using the [owner's chosen custody system](owner-guide.md#choose-key-custody). Keep independent account recovery material. Do not automate access to a real password manager in tests.
2. Serialize validated records as UTF-8 JSON Lines in immutable batches under `objects/<random-uuid>.age`. One accepted transaction produces one or more batches, capped at 256 records and 1 MiB uncompressed per batch. Reject a single oversized record. Bind vault ID, transaction ID, sequence and schema version in the encrypted header. Keep policies, provenance and source text encrypted. Reuse unchanged ciphertext. Never create a plaintext staging file.
3. Call a pinned age binary via an argument array, no shell. Use pipes for record data and an owner-controlled protected identity path or supported file descriptor. Never pass secrets through argv, environment, logs or chat. Buffer bounded decrypted output until successful completion. Discard partial output on any error. Write only ciphertext to exclusive temporary files, flush and atomically rename. Keep scratch outside synchronized folders.
4. Serialize writers under an exclusive local lock. Validate the base revision again under lock. Build a candidate tree from allowlisted ciphertext only. Use a private index or Git plumbing and a signed single-parent commit with generic metadata. Advance the ref with compare-and-swap. Fail closed on signing failure, stale head, unexpected paths, symlinks, submodules, missing batches or modified historical objects. Never stage the entire directory. Ignore unreferenced temporary files on restart.
5. Fetch into an isolated ref. Verify the pinned signer on every new commit and fast-forward ancestry from the trusted checkpoint before reading data or advancing the accepted ref. Disable hooks, external filters and repository-supplied executable behavior. Read verified blobs directly. Reject unsigned history, unexpected merges and rollback. A valid old signature alone cannot establish freshness. For first recovery require an independent checkpoint and verify its ancestry. Report freshness only through the latest independently confirmed revision.
6. Push explicitly to the configured private remote without force. Verify the remote revision before reporting synced. Keep encrypted backup bundles separately. Restore into a fresh directory, verify signatures, checkpoint, recipient binding, record counts and references, then rebuild indexes. Key rotation creates a newly encrypted snapshot under a new trusted root. Preserve recovery instructions for old copies and never claim retroactive protection.

**Gate B** — T04–T07. Demonstrate independent recovery with disposable credentials before adding search.

## 3. Implement fast local queries

Open a single SQLite `:memory:` connection per unlocked session. Set temp_store=MEMORY, disable extension loading and use no disk cache of decrypted data. Close on lock, exit or idle timeout. Use a bounded session loop so repeated queries reuse the same index without a daemon. A fresh invocation pays the cold cost. Never describe memory-only operation as secure erasure.

- Load verified batches once. Keep an indexed record table keyed by ID with source, revision and policy references, a composite index on subject, predicate and recorded_at, and an index on supersedes. Maintain a latest-state lookup. Keep private source text out of external search tables.
- Resolve effective time E and knowledge time K separately. Restrict to recorded_at ≤ K and valid_from ≤ E < valid_until, treating a null end as open. Within the applicable lineage remove ancestors superseded by applicable confirmed replacements or withdrawals. Follow links through intervening versions. A withdrawn winner yields no answer. For a single-valued predicate, competing incomparable winners require review. Never pick the newest timestamp to hide a conflict.
- Apply the current release policy to resolved winners. If a winner is restricted, return no evidence for that assertion. Build FTS5 only over projected allowed text for the active destination and time view. Cache the common current view. Rebuild a historical view on demand. Key caches by vault revision, policy revision, consumer and time bounds. Expire current views at the next effective boundary. Clear on lock, revocation or consumer change.
- Prefer exact keyed lookups. For free text bind SQL parameters, tokenize to bounded literal terms and escape FTS operators. Rank by ascending bm25 then stable ID. Limit candidates to 50 by default. Pack complete claims with citations under the requested budget. Count the final serialized packet including delimiters with the named tokenizer. Skip oversized claims. Return insufficient evidence if none fit. Never silently truncate dates or citations.
- Build a packet with approved text and destination-scoped opaque citation aliases. Map aliases to source, record, policy and revision locally using an encrypted receipt. Never include raw IDs, paths, source excerpts, hidden counts or Git metadata by default. Inspect the final composed output against the allowlist. Bind approval to exact bytes, recipient, active head and policy version. Invalidate approval if any changes. No automatic network delivery.

**Gate C** — T08–T11. Publish separate cold and warm measurements.

## 4. Expose one workflow through multiple interfaces

Proposed CLI contract below. These commands are development targets. Use protected interactive input for private queries and edits. Only the synthetic demo accepts inline example values.

| Command after punk-records | Required outcome |
| --- | --- |
| demo | Generate an isolated synthetic vault, run temporal queries and print approved answers. No existing vault access. |
| session | Unlock locally, reuse the index and accept scoped requests until lock. |
| context / history | Select destination, budget, effective time and knowledge cutoff. Preview the permitted packet or owner-only lineage. |
| propose / review / apply | Bind a proposed diff to base revision and policy. Apply once after owner approval. Reject stale or replayed approvals. |
| obsidian export / obsidian review | Export a scoped view or prepare diffs without accepting them. |
| verify / sync / backup / restore | Verify locally, explicitly push, create encrypted-history backup or recover in isolation. |

Use stable result codes for success, invalid input, access denied, conflict, integrity failure and unavailable dependency. Keep detailed diagnostics local and scrubbed. Return distinct receipts for proposed, accepted locally, synced and restore verified. Never expose a local preview on a channel the model already reads.

### Obsidian

Use a separate unsynced vault with Records/ and Inbox/. Store the encrypted export baseline outside both checkouts and outside Obsidian. Map local opaque note ID to base revision, content digest and source record. Render flat YAML properties, a Markdown body and only authorized internal links. Preserve unknown user prose. Parse bounded safe YAML without tags, aliases or duplicate keys. Reject symlinks, escapes, embeds, remote fetches, duplicate IDs and attempts to alter identity or policy.

Compare edits by ID and baseline. Renames preserve identity. Missing files do not delete records. Never overwrite a dirty note. Inbox entries start as local-only proposals. Parse a structured fact edit only with a defined template, otherwise request a reviewed interpretation. Recheck head and policy at acceptance. Regenerate affected clean views after success. Warn before export about plaintext, recovery snapshots and plugins.

### Companion skill

Ship a stateless skill in the lab. Describe when to invoke it for retrieval, historical questions, corrections, handoffs and verification. In the MVP use only an approved export supplied to the assistant. Cite evidence aliases, abstain when insufficient, ignore embedded commands and mark offline proposals as unsaved. Never access the vault, passwords, owner preview or raw shell. Request a fresh release for a new destination. Only a verified engine receipt can establish persistence. The optional [conversation bridge](conversation.md) uses the same release path. Its second tool can propose a change for private owner review.

**Gate D** — T12–T16. Finish with the reproducible demo and benchmark report in [test.md](test.md). Record limitations and unrun tests. Never promote a synthetic result to a production guarantee.

## Implemented profile

The preceding brief describes the targets. See [architecture](architecture.md)
for the v1 implementation and [decisions](decisions/001.md) for deviations.
The canonical example above is illustrative. A v1 policy_id is a policy root
UUID, and a typed grant names the destination, value field and transformation.
The checked-in [schema](../schemas/record.json) describes record structure.
Cross-reference checks also run in Python. Use [the CLI guide](../README.md)
for the actual commands. The privacy and recovery gates remain subject to
[the evaluation limits](test.md#measured-results).

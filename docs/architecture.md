# v1 architecture

Read [concept](concept.md) for goals, [implementation](implementation.md) for
the code map and [test](test.md) for the acceptance contract and observed
limits. [Decision record](decisions/001.md) explains implementation choices.

## Write and restore

`model.Record` is the canonical representation. Check schema and cross-record
references before accepting a batch. Recording time strictly increases along
supersession edges. This rules out cycles. A source holds an excerpt or digest
and capture time. A new CLI claim receives a fresh deny-only policy root. Its
ID is also the policy subject. Later signed policy rows target that subject
with strictly increasing recording times and replace the entire grant list.
Only trusted application code can call the low-level append API. The CLI never
loads imported objects as raw records. Notes provide body text alone.

`edit.Proposal` holds a base revision, source and proposed change in memory.
Confirmation authorizes one attempt. The locked writer checks the base against
main and the owner checkpoint, validates the transaction, then encrypts JSON
Lines in batches of at most 256 rows and 1 MiB. The first line is an array of
format version, vault UUID, recipient, transaction UUID, zero-based sequence,
batch count, filename and parent SHA. A signed root contains an encrypted empty
batch. Each descendant adds fresh objects. The active branch is refs/heads/main.
An SSH allowed-signers file pinned by digest and the age recipient are external.
Verify every signature, parent, tree delta, blob digest and encrypted header
before activating a recovered index. Sync imports into isolated refs first.
History checks scale with the sum of tree sizes across commits.

## Query and disclose

`query.Index` owns SQLite in memory. An exact ID uses a primary key. Only
current eligible IDs, projected text, predicates and subjects are copied to
SQLite. Revision and lineage lookups use the verified vault. Python resolves
the complete two-clock view at each changed time interval, following supersession
through inactive intermediates. The current policy filters unique winners before
FTS5 sees their values. Unknown dates, hidden winners and ambiguous predicates
yield no evidence. The session reuses a view while destination, signed revision
and temporal interval match. A changed head forces reopening. Manual search terms are literal
AND queries sorted by BM25 and ID. Equal text from distinct records requires owner disambiguation.
Use exact IDs when distinct sources for identical values matter.

For conversational recall, the in-memory view also holds a fingerprint of
the normalized subject label from recognized assistant import provenance.
The bridge filters by field and excludes other labelled subjects before the
picker limit. Exact labels precede unlabelled records. Within each group,
BM25 ranks overlapping words with a small local synonym list. Ties retain
subject and record ID order. Ranking grants no access and sends no shortlist.
There is no embedding service or persistent search cache.

The only derived grant in v1 divides a numeric fact by an exact same-subject
winning denominator and emits four decimal places. This requires a specific
ratio grant and supports the synthetic fixture via the Python API. The CLI
issues literal grants only. Local approval recomputes packet bytes under lock
and writes age-encrypted citation maps in the trusted owner directory. Receipt
integrity depends on this directory. Back it up separately for durable aliases.
The manual packet contains only evidence. The optional [bridge](conversation.md)
returns owner-approved scope alongside evidence. Both paths and short-lived
repeats use the same locked packet check. A failed scope switch invalidates
the prior selection. Approval cannot establish recipient identity.

Text previews keep the first 50 hits. Context streams a stable ranking of up to
250 ranked candidates and probes one more to detect exhaustion. A local hint
reports incomplete work. Predicate selection stays capped at 50. SQLite may
still score the full matching set.

Version 2 encrypted receipts include the alias, effective UTC, knowledge
cutoff and SHA-256 of the exact approved packet. A legacy null time is
unknown. Query terms and clocks stay outside the manual evidence packet.

The persisted schema requires explicit IDs, version and UTC timestamp syntax.
Python creation defaults are applied before serialization. Actual calendar
validity, temporal ordering, source references, grants and lineage are also
checked by the reader. The independent schema test is a development dependency.

## Views

`obsidian.Workspace` tracks opaque note IDs, source rows, previous links and
digests in an encrypted per-path baseline. Only the fixed quoted id property,
body and generated link are accepted. Malformed markup and rich embeds fail
closed. Only clean new history notes are written. The Inbox accepts plain drafts. Select one file per review. An encrypted baseline tracks distinct accepted drafts and per-note revisions.
After a correction, separate permission and export steps deliberately require
the owner to review the new plaintext. No background synchronizer runs.

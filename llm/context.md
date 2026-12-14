# Current architecture

Start with [architecture](../docs/architecture.md), [security](../SECURITY.md)
and [the owner guide](../docs/owner-guide.md). Use disposable fixtures only.

- `model` validates records and resolves both clocks. `vault` verifies the
  signed chain, checkpoint, owner profile and local review marker.
- `edit` owns proposals. CLI, Markdown and conversational changes share
  this path. The [startup picker](../docs/conversation.md#start-with-a-private-fact)
  reuses the owner grant review. New facts start private. Granting eligibility is separate.
- `query.Index` projects eligible values in memory. Conversational
  recall filters labels and ranks by BM25 before private owner selection.
  The evidence budget includes the citation. Preview approval and
  repeat requests revalidate the same packet under the owner lock.
- Manual packets contain evidence only. The optional bridge returns
  approved scope with evidence. See [decision 002](../docs/decisions/002.md)
  for the trusted client boundary and local review requirements.

One owner, one writer. No background sync or persistent plaintext index.
Run [contributor checks](../CONTRIBUTING.md) and see [open work](progress.md).

For owner-managed custody see [the guide](../docs/owner-guide.md#choose-key-custody).
Only trusted owner code supplies `keys=` or `--keys`. Keep providers out of
the engine and assistant tools. Preserve the portable default and test both.

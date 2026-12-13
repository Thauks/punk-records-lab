# Punk Records | Concept

**Engineering brief 0.4 · proposed MVP · single owner, one active writer**

Start here. Build in the order specified in [implementation.md](implementation.md). Use [test.md](test.md) as the release contract. These documents describe intended behavior. No security or performance result is claimed.

## The problem to prove

A person should be able to replace their laptop and AI assistant, recover their approved knowledge, and answer a time-sensitive question without uploading the explanation behind the answer. No persistent server, cloud inference, hosted database or specific model is required for the core workflow.

The smallest useful demonstration is a complete round trip. Record a preference, correct it retroactively, cite both versions, export only the permitted answer, review a change from Obsidian, then reproduce the result from a clean clone. A new assistant must be able to use the export without the decryption key.

## Ownership and trust

| Location | Responsibility | Exclusions |
| --- | --- | --- |
| Engine repository · public | Engine, schemas, CLI, skill, docs, tests, generated synthetic vault | Real notes, private identifiers, real exports, keys and traces |
| Owner vault · private | Encrypted records and signed revision history | Plaintext indexes, policies, private keys, executable code or agent instructions |
| Owner's trusted local process | Unlock, validate, query, enforce policy and approve exact changes | Background uploads and raw vault access by an assistant |
| Separate local Obsidian vault | Selected readable notes and drafts | Automatic mirroring of all personal data |
| Owner's chosen custody system | Recovery secrets, trusted public fingerprints and independent revision checkpoint | Automatic disclosure to an agent |
| Assistant or other recipient | Consume an explicitly released evidence packet | Direct database access, decryption, approval and unrestricted shell access to the owner's session |

Keep the two repositories independent. The private data uses the public engine through a versioned format. Run trusted, pinned code outside the data checkout. No runtime dependency on GitHub except remote synchronization. No requirement to install Obsidian, a model or a password-manager CLI for a synthetic demo.

## Five invariants

1. **Encrypt before persistence.** Treat every personal vault record as sensitive, including metadata, relationships, dates, sources and drafts. Encrypt the whole private dataset locally. Detection of personally identifiable information (PII) can miss values and cannot authorize release. Credentials never belong in memory records.
2. **Separate storage from disclosure.** Decryption grants the local engine access. Each destination receives its own allowlisted view. Default to denial, including for unknown fields, malformed policy and new destinations. A note visible in Obsidian is not automatically eligible for an AI assistant.
3. **Preserve evidence.** Record who asserted a claim, its supporting evidence, when it applied and when the system learned it. Keep user statements, imported evidence and model hypotheses distinct. A Git commit proves the history of a change under a trusted key, not the truth of its contents.
4. **Keep canonical data recoverable.** Maintain one accepted representation per fact or narrative. Indexes, graph views, summaries and assistant context can be regenerated. Drafts become durable only after acceptance. Pushed and independently backed-up are distinct states.
5. **Bound retrieval.** Run exact and full-text search locally within the permitted scope. Return the smallest sufficient evidence set. A million stored facts must never imply a million facts in the prompt.

## Example that drives the design

An owner usually meets on Tuesday. On 4 June 2026 they report that Thursday became effective on 1 June. The private reason is a separate linked record. The approved assistant view contains the day and an opaque citation.

| Question | Effective time | Knowledge cutoff | Result |
| --- | --- | --- | --- |
| What applies now? | 5 June | 5 June | Thursday |
| Looking back, what applied on 2 June? | 2 June | 5 June | Thursday |
| What could we have answered on 2 June? | 2 June | 2 June | Tuesday |
| Why did it change? | 5 June | 5 June | Insufficient approved evidence |

Use UTC for this fixture. A historical question always obeys today's disclosure restrictions. Resolving history before filtering prevents a hidden correction from silently reviving a stale answer.

## Disclosure model

| Mode | Behavior |
| --- | --- |
| Local only | Available to the owner in the trusted process. No Markdown export or external result. |
| Selected Obsidian view | Export explicitly selected text and safe links after a local preview. Assume plaintext remains on disk. |
| Selected assistant view | Permit only destination-specific fields, opaque aliases or explicit derived values. Preview the final bytes locally. |
| Excluded | Never ingest credentials, recovery phrases or signing keys. Decline ingestion when safe handling cannot be established. |

For example, a local calculation may release a spending ratio while withholding both inputs. Aliases and ratios can still identify people in combination. The owner must see the composed packet. The engine does not send it to a provider. A provider's retention policy applies after release.

## Limits and trade-offs

- Git exposes revision times, author metadata, ciphertext sizes and changed paths. Use a dedicated pseudonymous commit identity. Treat the remote as untrusted. Verify signed history and an independently stored checkpoint.
- Malware, a compromised unlocked account, screenshots, swap, backups and an agent with unrestricted local access can defeat these boundaries. Keep the approval UI and vault outside the model's execution environment.
- Removal from the active view cannot erase copies from prior clones or backups. Exclude material requiring guaranteed erasure from this design. Rotating keys protects future versions only.
- An in-memory index trades startup time and RAM for fewer persistent plaintext copies. Explicitly measure cold startup and warm queries. Ship a session that reuses the index, then optimize based on measurements.
- Begin with simple typed links, full-text ranking, a reviewed export and a stateless skill. Add vectors, graph traversal, a plugin or a read-only MCP adapter only after a measured gap. Keep one query and policy implementation across interfaces.

## Evidence and references

- [Letta context repositories](https://www.letta.com/blog/context-repositories/), [Basic Memory](https://docs.basicmemory.com/start-here/what-is-basic-memory) and [Zep](https://arxiv.org/abs/2501.13956) inform versioning, editable notes and temporal reasoning.
- [LongMemEval](https://arxiv.org/abs/2410.10813) and [Lost in the Middle](https://arxiv.org/abs/2307.03172) motivate testing corrections, abstention and recall under a fixed budget.
- [age format](https://age-encryption.org/v1), [Git signature verification](https://git-scm.com/docs/git-verify-commit), [SQLite FTS5](https://www.sqlite.org/fts5.html) and [in-memory SQLite](https://www.sqlite.org/inmemorydb.html) define implementation primitives.
- [Obsidian properties](https://help.obsidian.md/properties) and [file recovery](https://help.obsidian.md/plugins/file-recovery) explain the local editing and snapshot behavior.

## Implementation status

The synthetic preview implements the calendar round trip with an isolated bare
vault. The repositories in the ownership table illustrate roles only. Any
owner can use independent local paths and standard Git. See [architecture](architecture.md)
for actual behavior and [evaluation](test.md#measured-results) for limitations.

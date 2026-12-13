# Decision index

See [decision 001](../docs/decisions/001.md) and the [format overview](../docs/architecture.md).

- Bare signed trees avoid staging plaintext. Rechecking all history increases cold cost.
- A full in-memory projection prevents hidden text influencing rank. Rebuild on
  time interval or destination changes. Defer vectors until harder labels justify them.
- Per-record replacement grants make corrections private by default. Explicit
  re-export adds a step while keeping plaintext under owner control.
- UTF-8 bytes and fixed YAML strings avoid tokenizer downloads and a general
  YAML loader. This sacrifices context utilization and rich Markdown imports.
- Use disposable keys in a private directory for synthetic testing. Real custody,
  filesystem isolation and remote recovery require independent evaluation.

- Retain the original end date and require source chronology. Never manufacture
  dates for legacy receipts. Preserve time scope locally rather than adding it
  to assistant output.
- Require explicit disambiguation for equal values. Keep predicate selection
  local, with bounded scanning for approved text. Test intent separately.
- Distinguish checkpoint integrity, owner receipt coverage and local disclosure
  review. See docs/decisions/001.md and SECURITY.md for trust assumptions.

- Test approval across restore and revocation in tests/test_handoff_recovery.py.
  Independently verify the source behind each alias even when answers match.
  Track operator and recipient mistakes separately from engine test results.

- [Conversational access](../docs/decisions/002.md) limits in-memory reuse
  to one exact approved answer. Scope stays outside the receipt format.

- Show private source labels for local disambiguation. Decline duplicate
  labels, keep exact output inspectable and recheck approval after review.

- Plain save stays private. The optional second local decision grants
  eligibility only for the saved value and current destination. A new
  release still requires review. See the two-session MCP exercise.

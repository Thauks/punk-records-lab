# Current architecture

Python 3.12+ src package with Pydantic v2, SQLite FTS5, age 1.4.0 and Git SSH
signing. Start at cli.main and demo.demo. model.py validates canonical JSONL
and resolves two clocks. vault.py signs append-only bare Git trees and verifies
the external checkpoint. query.py projects the latest grants into memory and
maps approved citations to encrypted local receipts. edit.py and obsidian.py
share an owner-reviewed proposal. The skill consumes only released packets.

Use a disposable venv and follow CONTRIBUTING.md. The CLI requires POSIX
permissions, file locking and a private terminal. One writer, one selected edit per review,
one session view. Trust the local host and owner directory. No daemon, external
model or persistent plaintext index. Read SECURITY.md before broadening scope.
Resume from the next verification tasks in progress.md.

On a new checkout run the regression drill in tests/test_journey.py.
The review marker is local to the bare directory. Fresh restores need
reconciliation. The signer-free profile is restricted to inspection.
See docs/owner-guide.md for scope, receipt coverage and recovery semantics.

Inbox review persists a unique unchanged rename in its encrypted mapping.
After review the old filename can be reused for a new draft. Ambiguous moves
leave the previous mapping intact.

The owner reviews each alias against a local subject and field, then supplies
a label and question. Those inputs stay local. An assistant needs explicit
owner-approved scope separately and must abstain if that scope is missing.

Literal search takes priority. A small exact phrase fallback maps common
meeting questions to meeting_day inside the already projected view. Preserve
qualifiers. The assistant can use an explicit predicate for other topics.

Memory suggestions use memory.propose and the existing Proposal path.
Only a trusted local review can accept. New claims remain private and
corrections require the latest live literal citation.

Optional bridge development uses `.[bridge]` and examples/bridge_check.py.
The core CLI runs the private owner session. The separate stdio adapter has
two tools. Never pass owner paths or credentials to the model.

# Current architecture

Python 3.12+ src package with Pydantic v2, SQLite FTS5, age 1.4.0 and Git SSH
signing. Start at cli.main and demo.demo. model.py validates canonical JSONL
and resolves two clocks. vault.py signs append-only bare Git trees and verifies
the external checkpoint. query.py projects the latest grants into memory and
maps approved citations to encrypted local receipts. edit.py and obsidian.py
share an owner-reviewed proposal. The skill consumes only released packets.

Use a disposable venv and follow CONTRIBUTING.md. The CLI requires POSIX
permissions, file locking and a private terminal. One writer, one dirty note,
one session view. Trust the local host and owner directory. No daemon, external
model or persistent plaintext index. Read SECURITY.md before broadening scope.
Resume from the next verification tasks in progress.md.

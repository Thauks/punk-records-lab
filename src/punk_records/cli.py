"""Owner-only terminal. The only context output on stdout is an approved packet."""

import argparse
import getpass
import json
import os
import select
import signal
import sqlite3
import sys
import warnings
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

from .demo import demo
from .edit import Proposal, correction, permissions, reset_grants
from .model import check, now, resolve, screen, uid
from .obsidian import Workspace
from .query import AmbiguousEvidence, Index, Policy, approve, trace
from .vault import Conflict, Denied, Integrity, Vault, digest, safe


def show(*items) -> None:
    print(*items, file=sys.stderr, flush=True)


def ask(prompt: str) -> str:
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise Denied
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        signal.alarm(120)
        try:
            return screen(getpass.getpass(prompt + " > "))
        finally:
            signal.alarm(0)


def confirm(prompt: str) -> None:
    if ask(prompt + " [type yes]") != "yes":
        raise Denied


def remote() -> str:
    value = ask("Trusted absolute local path or credential-free SSH/HTTPS URL")
    url = urlsplit(value)
    check(
        not url.password
        and not url.query
        and not url.fragment
        and not any(c.isspace() for c in value)
    )
    if not url.scheme:
        check(Path(value).is_absolute())
        return str(safe(Path(value)))
    check(
        url.scheme in ("https", "ssh")
        and url.hostname
        and url.username in (None, "git")
    )
    return value


def dates():
    return ask("Effective UTC (blank now)") or None, ask(
        "Knowledge cutoff UTC (blank now)"
    ) or None


def query(v: Vault, idx: Index, release: bool) -> None:
    dest = ask("Destination")
    e, k = dates()
    q = ask("Literal terms, @predicate or #record-uuid")
    idx.select(dest, e, k)
    v.guard(idx.head)
    if q.startswith("@"):
        choices = idx.by_predicate(q[1:])
        if choices:
            for pos, (i, body) in enumerate(choices, 1):
                show(pos, idx.rows[i].subject, ascii(body))
            choice = int(ask("Select local subject by number"))
            check(1 <= choice <= len(choices))
            q = "#" + choices[choice - 1][0]
    if not release:
        show(json.dumps(idx.search(q)))
        return
    budget = int(ask("UTF-8 byte budget (default 512)") or 512)
    try:
        pkt = idx.packet(q, budget)
    except AmbiguousEvidence:
        show(
            "Multiple claims need disambiguation. Use @predicate to select a subject or #record-uuid for separate releases."
        )
        raise Conflict from None
    if idx.scan_limited:
        show("Local work limit reached. Refine the query for a more complete search.")
    if not pkt:
        show("Insufficient approved evidence within budget.")
        return
    show("Owner only. Match each citation to its local subject and field.")
    for cite, record_id in pkt.refs:
        row = idx.rows[record_id]
        show(cite, "Subject", row.subject, "Field", ascii(row.predicate))
    subject = ask("Subject label for this release (local only)").strip()
    check(0 < len(subject) <= 160)
    question = ask("Specific question this evidence answers (local only)").strip()
    check(0 < len(question) <= 160)
    show("Owner review only. Subject", ascii(subject), "Question", ascii(question))
    show("Effective UTC", pkt.effective, "Known UTC", pkt.known)
    show("Destination", ascii(dest), "Preview", pkt.data.decode())
    show("SHA-256", digest(pkt.data))
    show(
        "Recipient identity unverified. Share approved scope separately. Never copy the local preview."
    )
    confirm(
        "Confirm the subject and question match every citation and approve this exact export to stdout"
    )
    sys.stdout.buffer.write(approve(v, idx, pkt, q, budget, e, k, dest))
    sys.stdout.flush()
    show(
        "Export approved. No delivery performed or recipient authenticated by the engine."
    )
    show("New receipt state. Refresh your protected owner backup.")


def review_interval(p: Proposal) -> Proposal:
    if p.valid_until:
        show("Exclusive end UTC", p.valid_until)
        end = ask("Blank keeps end, open removes it, or enter a replacement UTC")
        if end:
            p = replace(p, valid_until=None if end == "open" else end)
    show("Proposed", ascii(p))
    return p


def edit(v: Vault, action: str) -> None:
    if action == "policy":
        i = ask("Record UUID")
        grant = permissions(
            v,
            i,
            ask("Replace destinations (space-separated, blank revokes all)").split(),
        )
        show(ascii(v.rows[i].value), grant.model_dump_json())
        confirm("Replace all grants on this record, including historical queries")
        v.append([grant], v.head)
        return
    if action == "add":
        subject = ask("Subject UUID (blank creates one)") or uid()
        predicate = ask("Predicate (lowercase slug)")
        kind = ask("fact or note")
        check(kind in ("fact", "note"))
    else:
        i = ask("Record UUID")
        show("Original", ascii(v.rows[i].value))
    value = None if action == "withdraw" else ask("Reviewed value, never credentials")
    effective = ask("Effective UTC, e.g. 2026-06-01T00:00:00Z")
    evidence = ask("Source excerpt or digest")
    p = (
        Proposal(v.head, subject, predicate, kind, value, effective, evidence)
        if action == "add"
        else correction(v, i, value, effective, evidence)
    )
    p = review_interval(p)
    confirm("Accept locally with no disclosure grants")
    show("Record", p.accept(v))


def notes(v: Vault, mode: str) -> None:
    show(
        "Use a dedicated unsynced directory. Plaintext, plugins and recovery snapshots may retain exported data."
    )
    w = Workspace(v, Path(ask("Workspace path")))
    if mode == "review":
        try:
            changes = w.review()
        except Conflict:
            show(
                "Related history or permissions changed. Preserve your file, compare history and review a fresh export in a new directory."
            )
            raise
        for pos, (path, body) in enumerate(changes.values(), 1):
            show(pos, ascii(path.name), ascii(body))
        if len({body for _, body in changes.values()}) < len(changes):
            show("Identical content in distinct files. Each requires review.")
        if not changes:
            show("No changes")
            return
        choice = int(ask("Review one file by number")) if len(changes) > 1 else 1
        check(1 <= choice <= len(changes))
        a = list(changes)[choice - 1]
        p = w.proposal(a, ask("Effective UTC"))
        if p.parent:
            show("Original", ascii(v.rows[p.parent].value))
        p = review_interval(p)
        confirm("Accept local-only revision and restore original history note")
        show("Accepted locally", w.accept(a, p, now))
        return
    plan = w.plan()
    for _, _, data in plan.values():
        show(ascii(data.decode()))
    if plan:
        confirm("Write these plaintext history notes")
        w.export(plan)
    elif w.head != v.head:
        w.export(plan)
    show("New notes", len(plan))


def history(v: Vault) -> None:
    e, k = dates()
    stamp = now()
    groups = resolve(v.rows, e or stamp, k or stamp)
    policies = Policy(v.rows).latest
    term = ask("Owner history filter by ID, predicate or value (blank all)").casefold()
    if not v.reviewed:
        show("Policy freshness unknown. Reconcile before sharing.")
    show(
        "Grants reflect the latest local policy, even for past dates. No delivery implied."
    )
    for r in v.rows.values():
        if term not in " ".join([r.id, r.predicate, r.value or ""]).casefold():
            continue
        winners = groups.get((r.subject, r.predicate), [])
        status = (
            "conflict" if len(winners) > 1 else "active" if r in winners else "history"
        )
        show(status, json.dumps(r.model_dump()), v.revisions[r.id])
        if r.source_id:
            policy = policies.get(r.policy_id)
            grants = policy.grants if policy else ()
            show(
                "Local grants:",
                ", ".join(f"{g.destination} ({g.transform})" for g in grants) or "none",
            )


def run_query(v: Vault, action: str) -> None:
    idx = Index(v.rows, v.head, v.revisions)
    try:
        if action != "session":
            query(v, idx, action == "context")
        else:
            while True:
                show("Type search or lock (idle lock after 120 seconds)")
                if (
                    not select.select([sys.stdin], [], [], 120)[0]
                    or sys.stdin.readline().strip() != "search"
                ):
                    break
                query(v, idx, False)
    finally:
        idx.close()


def setup(
    root: Path,
    keys: Path | None,
    confirm: Callable[[str], None],
    show: Callable[..., None],
) -> None:
    import shutil
    from contextlib import redirect_stdout
    from io import StringIO

    from .vault import locations, public_recipient, public_signer

    missing = [
        name
        for name in ("age", "age-keygen", "git", "ssh-keygen")
        if not shutil.which(name)
    ]
    if missing:
        show("Missing on PATH:", ", ".join(missing))
        raise Denied
    if root.exists() or not root.parent.is_dir():
        show("Choose a new folder under an existing private directory with --lab PATH.")
        raise Denied
    try:
        locations(root / "data.git", root / "owner", keys)
    except ValueError as exc:
        show(
            "Use separate physical paths outside Git and private permissions for external keys."
        )
        raise Denied from exc
    show(
        "Synthetic preview only. Use an unsynced private location outside assistant workspaces."
    )
    show("New folder:", ascii(str(root)))
    if keys is None:
        show(
            "Generates readable keys in owner/. For external custody cancel and use --keys DIR."
        )
    else:
        show(
            "Uses your existing external test keys. Supply --keys DIR on future commands."
        )
    confirm("Run a disposable restore test and create an empty lab here?")
    try:
        with redirect_stdout(StringIO()):
            demo()
    except (Integrity, ValueError, OSError, sqlite3.Error) as exc:
        show(
            "Self-test failed. Check Git 2.34+, OpenSSH, SQLite FTS5 and both age tools at v1.4.0."
        )
        raise Denied from exc
    if keys is not None:
        public_recipient(keys / "identity")
        public_signer(keys / "sign")
    root.mkdir(mode=0o700)
    v = Vault.create(root / "data.git", root / "owner", keys=keys).open()
    show("Restore test passed. Empty lab verified.", v.head)
    show("Protect owner/ and your keys separately from data.git.")
    show("Use --lab with the folder above for verify, add, history and backup.")


def execute(args) -> None:
    if args.lab is not None or args.action == "setup":
        if args.vault or args.owner:
            show("Use --lab or the explicit --vault and --owner pair.")
            raise Denied
        root = safe(args.lab or Path("punk-lab"))
        if args.action == "setup":
            if args.read_only:
                raise Denied
            setup(root, args.keys, confirm, show)
            return
        args.vault, args.owner = root / "data.git", root / "owner"
    run_action(args)


def assist(v: Vault, args) -> None:
    from .bridge import serve

    v.require_review()
    endpoint = args.endpoint
    if endpoint is None:
        if args.lab is None:
            show("Specify the endpoint or use --lab.")
            raise Denied
        endpoint = safe(args.lab) / "link" / "records.sock"
        if not endpoint.parent.is_dir():
            show(
                "First run punk-records-bridge --prepare LAB/link in the trusted adapter environment."
            )
            raise Denied
    show("Synthetic session. Verify the trusted client yourself. Ctrl-C stops.")
    dest = ask("Destination for this client")
    show("Connect within two minutes after local review. Review each new request here.")
    serve(v, endpoint, dest, ask, review_access=args.review_access)
    show(
        "Session closed. Restart both sides to reconnect. Check history before retrying a save and refresh your owner backup."
    )


def restore(path: Path, state: Path, keys: Path | None) -> None:
    if path.exists() or not (safe(state) / "anchor").is_file():
        show(
            "Use a new vault path and a protected copy of the matching owner directory. Do not run setup on the recovery target."
        )
        raise Denied
    show(
        "Restore from a trusted bundle or remote. Use a separate owner copy and matching keys."
    )
    v = Vault.restore(path, state, remote(), keys=keys)
    show("Restore verified", v.head, len(v.rows), "records")
    show(v.coverage())
    show(
        "Compare the head with your independent record. Inspect history and trace a known citation."
    )
    show(
        "Policy freshness unknown. Use reconcile before sharing. Never use this copy as its own proof."
    )


def backup(v: Vault, *, external: bool) -> None:
    show(
        "Choose a new private bundle path outside the lab. This saves encrypted history only."
    )
    v.backup(Path(ask("New bundle path")))
    show("Bundle created", v.head, len(v.rows), "records")
    show(v.coverage())
    show(
        "Record this head independently. Protect a matching copy of the entire owner directory separately."
    )
    if external:
        show("Keep an independent recovery copy of the external keys too.")
    show("Test restore in a fresh location. Refresh after edits and new receipts.")


def run_action(args) -> None:
    if args.action == "demo":
        demo()
        return
    if not args.vault or not args.owner:
        raise ValueError
    path, state = args.vault, args.owner
    action = args.action
    reader_actions = {"verify", "search", "session", "history", "trace"}
    if args.read_only and action not in reader_actions:
        raise Denied
    if action == "init":
        v = Vault.create(path, state, keys=args.keys)
        show("Initialized. Protect the owner directory and back up all keys.", v.head)
        return
    if action == "restore":
        restore(path, state, args.keys)
        return
    try:
        v = Vault(path, state, read_only=args.read_only, keys=args.keys).open()
    except (FileNotFoundError, Denied):
        raise
    except Exception as exc:
        raise Integrity from exc
    if v.read_only and action not in reader_actions:
        raise Denied
    if action == "reconcile":
        if v.reviewed:
            show(
                "Local review already complete. External freshness is not independently monitored."
            )
            return
        decision = ask(
            "Latest head from independent custody, or reset to revoke every grant"
        )
        if decision == "reset":
            confirm(
                "Revoke all previous grants in this copy and start with local-only access"
            )
            reset_grants(v)
        else:
            confirm("Confirm the checkpoint came from a current independent record")
            v.reconcile(decision)
        show("Local policy review complete", v.head)
        return
    if (
        not v.reviewed
        and action not in reader_actions
        and action != "backup"
        and not (action == "sync" and args.mode == "fetch")
    ):
        show("Policy freshness unknown. Reconcile before writing or sharing.")
        raise Denied
    if action == "assist":
        assist(v, args)
        return
    if action == "rotate":
        from .vault import locations, public_recipient, public_signer, separate

        if args.keys is not None and args.new_keys is None:
            show("External custody requires a fresh --new-keys directory for rotation.")
            raise Denied
        new_path, new_state = (
            Path(ask("New vault path")),
            Path(ask("New owner directory")),
        )
        targets = locations(new_path, new_state, args.new_keys)
        separate(*v.locations, *targets)
        if args.new_keys is not None:
            check(public_recipient(args.new_keys / "identity") != v.recipient)
            check(public_signer(args.new_keys / "sign") != public_signer(v.sign))
        confirm("Create a new trust root retaining all canonical records and policies")
        with v.locked():
            v.guard(v.head)
            new = Vault.create(new_path, new_state, keys=args.new_keys)
            if v.rows:
                new.append(list(v.rows.values()), new.head)
            check(new.open().rows == v.rows)
        show(
            "New independent snapshot verified. Old keys still unlock previous copies.",
            new.head,
        )
    elif action == "verify":
        show("Verified", v.head, len(v.rows), "records")
        show(
            "Policy review complete locally. External freshness unmonitored."
            if v.reviewed
            else "Policy freshness unknown. Reconcile before disclosure."
        )
        show(v.coverage())
    elif action == "backup":
        backup(v, external=args.keys is not None)
    elif action == "sync":
        target = remote()
        if args.mode == "push":
            confirm("Push signed encrypted history to " + ascii(target))
            v.push(target)
            show("Remote head verified", v.head)
        else:
            v.fetch(target)
            show("Fetched and verified", v.head)
    elif action == "obsidian":
        notes(v, args.mode)
    elif action == "trace":
        try:
            receipt = trace(v, ask("Citation"))
        except FileNotFoundError:
            show(
                "Citation absent from this owner copy. Check the alias and its backup date."
            )
            show(v.coverage())
            raise
        show(json.dumps(receipt))
        for _, source, _ in receipt[-1]:
            show(ascii(v.rows[source].value))
    elif action == "history":
        history(v)
    elif action in ("context", "session", "search"):
        run_query(v, action)
    elif action in ("policy", "add", "correct", "withdraw"):
        edit(v, action)
        show("Accepted locally", v.head)
    else:
        raise Denied


def parser():
    p = argparse.ArgumentParser(prog="punk-records")
    p.add_argument(
        "--read-only",
        action="store_true",
        help="Local inspection without a signing key",
    )
    p.add_argument("--lab", type=Path, help="Folder containing data.git and owner")
    p.add_argument("--vault", type=Path, help="Bare encrypted Git directory")
    p.add_argument("--owner", type=Path, help="Private owner state and checkpoints")
    p.add_argument(
        "--keys",
        type=Path,
        help="Owner-provisioned private directory with identity and optional sign",
    )
    subs = p.add_subparsers(dest="action", required=True)
    subs.add_parser("setup", help="Check prerequisites and create a disposable lab")
    for action in [
        "demo",
        "init",
        "verify",
        "add",
        "correct",
        "withdraw",
        "policy",
        "search",
        "context",
        "session",
        "history",
        "trace",
        "backup",
        "restore",
        "reconcile",
    ]:
        subs.add_parser(action)
    subs.add_parser("rotate").add_argument(
        "--new-keys", type=Path, help="Fresh owner-provisioned key pair"
    )
    assist_parser = subs.add_parser("assist")
    assist_parser.add_argument(
        "--review-access",
        action="store_true",
        help="Review one recent private fact before starting a session",
    )
    assist_parser.add_argument(
        "endpoint",
        nargs="?",
        type=Path,
        help="Defaults to link/records.sock under --lab",
    )
    subs.add_parser("obsidian").add_argument("mode", choices=["export", "review"])
    subs.add_parser("sync").add_argument("mode", choices=["fetch", "push"])
    return p


def main() -> int:
    os.umask(0o077)

    def timeout(*_args):
        raise Denied

    signal.signal(signal.SIGALRM, timeout)
    try:
        execute(parser().parse_args())
        return 0
    except (Denied, KeyboardInterrupt, EOFError):
        code, msg = 3, "Denied or cancelled"
    except Conflict:
        code, msg = 4, "Conflict. Reopen and review changes"
    except Integrity:
        code, msg = 5, "Verification or external operation failed"
    except FileNotFoundError:
        code, msg = 6, "Missing file or executable"
    except Exception:  # noqa: BLE001 - redact all boundary failures
        code, msg = 2, "Invalid input or unavailable operation"
    show(msg)
    return code

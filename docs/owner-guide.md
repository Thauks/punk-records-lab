# Your first synthetic vault

Start with the [installation guide](../README.md#run-the-demo) and read [Security](../SECURITY.md). Use disposable data only.

## Guided setup

In a private terminal outside Git, synced folders and assistant workspaces,
run `punk-records setup`. Confirm with `yes` to create a new `punk-lab`
with readable test keys in `owner/`. For a different location use
`punk-records --lab schedule-lab setup`. For an existing external test
key pair, read [key custody](#choose-key-custody) and add `--keys keys`
before the command name on every invocation. Setup never installs software,
opens a host connection or overwrites a lab. If creation is interrupted,
preserve any partial files and use a fresh path.

For the walkthrough below, stay in the parent folder. Define this shortcut
and skip the directory creation, second function definition and `init` step.
Substitute your chosen folder and add any external key option before `"$@"`.

```sh
records() { punk-records --lab punk-lab "$@"; }
records verify
```

## Try a vault

Leave the engine checkout. Choose a **new, private, unsynced directory** outside
any Git repository. The CLI hides prompt input, including confirmations. Paste
one answer at a time. Use a trusted terminal, never a shared assistant shell.

```sh
mkdir -m 700 schedule-lab
cd schedule-lab
records() { punk-records --vault data.git --owner owner "$@"; }
records init
records add
records history
records policy
records context
```

1. In `add`, leave subject blank for a new UUID. Enter `meeting_day`, `fact`,
   `Tuesday`, `2026-05-01T00:00:00Z`, then `Synthetic calendar`. Review the
   proposal and type `yes`. Save the displayed record UUID locally.
2. In `history`, leave both clocks blank for now and enter `meeting_day`.
   To inspect a single fact, enter its record UUID instead. Under each fact,
   **Local grants** lists destinations and transformations from the latest
   local policy, even for past dates. A grant alone proves neither eligibility
   at that date nor delivery. Reconcile a restored copy before sharing.
3. In `policy`, paste the record UUID, enter `assistant-demo obsidian` and
   confirm. This replaces all grants on this record. A blank list revokes them.
4. In `context`, enter `assistant-demo`, leave both times blank, enter
   `@meeting day`, choose your subject and leave the byte budget blank.
   Enter a subject label and the specific question and inspect the exact JSON before typing `yes`. Only that packet goes to stdout.
   Give the approved JSON directly to the intended assistant. Nothing is sent
   automatically. Use `records trace` and the citation to inspect local evidence.
5. Run `records correct` with the old UUID, `Thursday`, the effective UTC time
   and a new source. Grant the new UUID separately. Use `withdraw` to end a
   lineage. The CLI records acceptance time locally. Use the demo for backdated
   knowledge cutoffs. Unknown effective dates never win.
6. Use `search` for a scoped preview or `session` for repeated searches.
   Type `search` at the session menu, then follow hidden prompts. Enter `lock`
   to close. A 120-second idle prompt closes the session. Search uses literal
   terms with a fallback to exact predicates. No natural language interpretation is assumed.

Corrections inherit the original exclusive end. During CLI or Markdown review, leave the end blank to retain it, enter a new UTC end or type `open` to remove it. The start must precede the chosen end.

For a prepared assistant connection, [review a recent private fact at startup](conversation.md#start-with-a-private-fact)
to skip the history and UUID steps. The normal `policy` command still handles
revocation and multiple destinations.

### Finding a value you forgot

Enter `@meeting day` to pick an eligible subject locally by number. The picker
shows up to 50 matches. Only the approved value and citation go into the packet.
Literal text takes priority. A small set of calendar questions such as “When
do we meet?” falls back to meeting_day. Other terms fall back to the matching
field with spaces normalized to underscores. Extra qualifiers are preserved.

Identical approved values across distinct records require separate scoped
exports. Use `@predicate` and choose the subject or specify its exact record.

### Manual handoff

Match each citation to its local subject and field. Enter a short subject label
and specific question. If any citation belongs to another team, cancel and
select the intended record with `@predicate`. A shared value can hide a mismatch.
Review both clocks, destination, exact bytes and SHA-256 in a private terminal.
The CLI requires nonempty labels. Only you can assess their meaning.

Only the approved JSON goes to stdout. Keep the preview and internal IDs private.
Separately approve a statement such as “For orbit only, answer Amber’s meeting
day effective June 2 at noon UTC using knowledge through June 5 at noon UTC,
2026.” If even a pseudonym is sensitive, stop. Check the recipient yourself.
The engine cannot verify delivery, control copies or erase an earlier release.

For an independent two-person check, use two fictional teams and two destinations.
Have one reviewer match the approved packet to its question and the other decline
an unlabeled packet. Change a permission, request a fresh export and confirm the
revoked destination gets nothing. Record only outcomes. Automated tests simulate
these handoffs. Human verification is still required.

## Edit a controlled view

Run `records obsidian export`, enter a new sibling directory such as `notes`,
review the proposed plaintext files and approve. Open that directory as a
separate Obsidian vault with sync and third-party plugins disabled. Disable
automatic link rewrites. History notes may link to their approved predecessor.
Keep the quoted YAML id, delimiters, final newline and generated link intact.
Rename a file freely. Edit one fact body on a single line, or put one plain
Markdown draft in Inbox. Close the editor before reviewing.

Use `records obsidian review`, specify an effective UTC time and approve the
diff. The prior note is restored. The new record starts local-only. Grant its
UUID with `policy`, then repeat `obsidian export` for the new history note.
Missing notes never delete records. Review one pending change per pass. Back up
dirty files privately before manually reconciling stale edits in a fresh view.
Revocation cannot recall earlier plaintext. Remove obsolete copies yourself.

A clean refresh can update the workspace checkpoint without rewriting notes.
Each note retains its original revision. Unrelated commits allow review.
If related history or permissions changed, keep the dirty file private and
compare it with owner history and a fresh view before proposing a correction.

Inbox review lists files independently and accepts one selection per pass.
An unchanged rename is recognized when unambiguous. For ambiguous renames
or legacy digest-only matches, compare owner history before moving previously
accepted files outside Inbox. Keep private backups during reconciliation.

## Choose key custody

The default `init` creates two private files in the owner directory. To use
your own custody system, provision a **separate** private directory before
initialization. Point the owner CLI at it on every operation. Only the
directory path goes on the command line. No account or provider SDK is required.

| File | Owner supplies |
| --- | --- |
| `identity` | One unlocked age X25519 identity |
| `sign` | An unlocked OpenSSH Ed25519 private key for a writer. Omit it for inspection. |

Use an owner-only directory (0700) with regular files (0600), outside Git,
the vault, owner state and synced or shared directories. Symlinks are
rejected. Keep the files available and unchanged for the whole command.
The owner or their local provider handles unlocking, lifetime and cleanup.
The files are readable while supplied. Never put key contents in chat,
command arguments, environment variables or a repository.

For a **new disposable vault** with an already provisioned pair in `keys`,
use this function in place of the default one above.

```sh
records() { punk-records --vault data.git --owner owner --keys keys "$@"; }
records init
records verify
```

For an existing vault, use a protected copy of the matching owner state
without `identity` or `sign` and provide the original pair separately.
Run `verify` against the existing vault and compare your independent
checkpoint. Never rerun `init`. Keep the original recovery set protected
until a separate restore succeeds. Use only one active writer.

For an isolated reader, use a separate matching owner state and a directory
containing only the identity. Run `punk-records --vault data.git --owner reader
--keys reader-keys --read-only verify`. Keep signing access off that account.
Only the owner CLI takes these paths. Never put them in assistant settings.

## Recover and synchronize

For a guided lab, run `punk-records --lab punk-lab backup` and enter a new
bundle path outside the lab. Record the printed head independently. Protect
a separate copy of the entire `punk-lab/owner` directory after the command
finishes. Keep external keys in independent custody. A bundle alone cannot
restore your data.

For a drill, prepare a fresh private folder named `recovered` with just the
matching protected owner copy at `recovered/owner`. Skip setup. Add
`--keys DIR` before each action when using external keys.

```sh
punk-records --lab recovered restore
punk-records --lab recovered verify
punk-records --lab recovered history
```

Enter the absolute bundle path at restore. Compare the reported head and
record count with your independent log. Check a known fact and recent
citation privately. [Reconcile permissions](#reconcile-restored-permissions)
before sharing. Keep the original lab intact and use one active writer.

### Explicit paths and synchronization

Use `records verify` and `records backup` with a new destination outside all
three locations. Store the bundle independently of a **matching protected copy of
the entire owner directory**, including the checkpoint. With external custody,
also recover the matching private keys independently and add `--keys keys`
before each command below, including restore and reconcile. Refresh the backup
after changes. On a fresh machine install the same tools, recover the owner
copy to a private directory and run

```sh
punk-records --vault recovered.git --owner recovered-owner restore
punk-records --vault recovered.git --owner recovered-owner verify
```

At the restore prompt enter the absolute bundle path or a trusted remote URL.
Check the reported revision and record count against the independent backup
log, inspect history and repeat a known query. Use a new target and an isolated
owner copy for drills. An older checkpoint proves freshness only through that
revision. Never downgrade a live checkpoint. Confirm the latest policy before
releasing anything from a recovered copy.

`records sync push` explicitly pushes main without force and checks the remote
head. `records sync fetch` verifies a fast-forward. Supply a dedicated private,
empty bare remote by absolute path or a credential-free ssh:// or https:// URL.
Transport authentication must already work with isolated Git configuration.
Only local file transport has been tested. Never pass tokens in a URL.
Resolve divergence offline, retaining both histories. `records rotate` creates
a verified new root with fresh keys and all canonical records. Keep the old
owner copy and keys for old history and receipts. Use a new remote for the new root.
External custody requires `records rotate --new-keys fresh-keys` with a new
directory, a new identity and a new signer. Use the new paths thereafter.
Rotation cannot revoke access to old copies.

### Receipt coverage

A context release creates owner files without changing the Git head. Run backup
again, then protect a new matching owner copy. The encrypted coverage checkpoint
summarizes local receipt ciphertext at bundle creation. Verify compares it to
the local inventory. A match cannot prove a separate copy exists or rule out
later releases elsewhere. On restore, trace a known recent citation and compare
the checkpoint with your independent log before relying on coverage.

### Inspect without a signing key

Follow the [reader setup](../SECURITY.md#signer-free-inspection) on an isolated
account. Run `punk-records --read-only --vault data.git --owner reader verify`.
A profile containing `sign` is denied. Select a separate reader directory and
leave the writer profile intact. Readers cannot fetch or reconcile.

### Reconcile restored permissions

Restoring verifies history through a checkpoint. It cannot discover an unseen
later revocation. New restores and older vaults without a local review marker
start in local inspection mode. With a writer profile, verify, history,
search, trace and fetch remain available. Export, push and rotation wait for a local reconciliation decision.

Use `punk-records --vault recovered.git --owner recovered-owner reconcile`.
Supply the latest full head from independent custody. Do not use the restored
copy itself as proof. Fetch a known newer revision before retrying a mismatch.
If currency cannot be established, type `reset` and confirm an offline reset
of **all** grants. Reauthorize selected records individually and use a separate
remote for a diverged copy. Restored copies cannot recall previously released
data. Keep the local marker under the same trusted custody as the checkout.

See [architecture](./architecture.md), [skill](../skills/punk-records/SKILL.md),
[contributing](../CONTRIBUTING.md) and [roadmap](./roadmap.md).

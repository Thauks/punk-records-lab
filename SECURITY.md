# Security scope

Synthetic evaluation only. The code has had no independent audit. Please report
issues privately to the maintainer with a minimal synthetic reproduction. Never
attach a real vault, key, terminal transcript or decrypted record.

## Trust boundaries

- Run trusted installed code, Git, OpenSSH and age on an isolated, encrypted
  owner device. Keep PATH, local Git metadata, clock, terminal, OS account and
  owner directory under exclusive control. Use a separate OS account or machine
  for assistants. A skill cannot sandbox an assistant with arbitrary shell access.
- Private keys are **readable files** during use. The portable default stores
  both in the owner directory. With [external custody](docs/owner-guide.md#choose-key-custody)
  the owner supplies them separately via `--keys`. Protect that directory for
  the entire session. Permissions cannot isolate other processes on the account.
  Keep offline encrypted recovery copies, signing trust, recipient and latest
  checkpoint separate from Git. A password manager may help with custody.
  Never supply secrets through prompts, arguments, environment, notes or chat.
  Pattern rejection catches some known key formats only. Review all data yourself.
- Use fresh paths outside any checkout. Never open a downloaded bare repository
  as local storage. Restore through the CLI into a new directory. Only use trusted
  local remote paths. A local Git transport can run the remote site's configuration.
  Untrusted remote **content** is checked against the signed chain and checkpoint.
  Transport programs and filesystem metadata are trusted. Resource exhaustion,
  malicious Git implementations and concurrent filesystem replacement are outside scope.
- The engine invokes Git with isolated configuration and disabled hooks. Only
  signed append-only trees are accepted. An independently held older checkpoint
  cannot detect withholding of later commits. Git reveals sizes, timing and batch
  identifiers. A malicious signer can assert false information. A signature
  authenticates history, never the truth of a statement.
- Current grants apply at all query cutoffs. Obsidian history grants authorize
  a full value even if superseded. They are independent of assistant permissions.
  Review composed packets for indirect identification and prompt injection.
  Never pipe a terminal session to an assistant. Only release approved JSON.
  An assistant with direct owner access can bypass all CLI controls.
- Plaintext can persist in memory, OS swap, crash dumps, terminals, backups,
  clipboard and editor caches. Export only to a private unsynced workspace.
  Avoid open editors during export and import. Signed acceptance and file refresh
  are separate operations. Check history before retrying after an interruption.
  Recovery cannot erase earlier copies. Rotation cannot protect past disclosures.
- If verification fails, stop disclosure, preserve the evidence and restore a
  known-good pair to an isolated directory. Compare checkpoints and policy with
  an independent record. On key compromise establish a new trust root from
  independently verified data and retire the old remote. No automatic rollback.

## Owner-managed keys

The engine pins the age recipient and SSH verification key at initialization.
Verify the pair you provision before trusting that first binding. Existing
vaults check supplied keys against the pinned state. External mode refuses
mixed profiles and never generates replacement keys or copies them into
owner state. Back up the provider-held pair independently of owner state.
The engine does not manage storage, unlocking, cleanup or recovery for you.
This file interface does not support non-exportable keys or agent signing.
Keep provider integrations outside the assistant and public engine.

## Signer-free inspection

Use an isolated encrypted device or OS account. Have the owner provision a
private directory (0700) with matching protected copies (0600) of only
`identity`, `allowed` and `anchor`. Keep the signing secret off this account.
Use an engine-created local vault at precisely that independently confirmed
checkpoint. Run `punk-records --read-only --vault data.git --owner reader verify`.
Replace verify with search, session or history. A lock file may be created.
Trace also requires matching encrypted receipts. A missing `sign` file
automatically selects inspection mode. Keep the complete writer backup offline.

Explicit `--read-only` refuses a profile containing `sign` (exit 3). If denied,
check the selected owner directory and provision a separate reader. Preserve
the writer's signing key. This check covers only the expected filename at
startup. It cannot detect renamed copies, other accessible profiles or keys
held elsewhere on the device.

| Capability | Required local material |
| --- | --- |
| Verify signatures | Pinned signer list and trusted checkpoint |
| Verify records and search | Above plus age identity |
| Trace | Reader material plus corresponding encrypted receipt |
| Commit, change grants or rotate | Full writer profile |
| Backup, restore, sync or export in this CLI | Writer profile by policy |

The reader can see all decrypted records. The flag constrains application
operations only. It cannot isolate files already accessible to the same OS
account. Keep a separate writer profile for intentional changes.

### Independent drill still required

Have another operator restore a synthetic backup on a second device. Compare
the independent checkpoint and test a recent citation. Then provision the
signer-free reader and verify that search works while mutation is denied.
Record only software versions and outcomes. Test loss of signing custody
separately from loss of the decryption identity. Rehearsal on one host cannot
complete this gate.

## Optional conversation bridge · synthetic preview

Only a **trusted, tool-only host** may run the adapter on the owner account.
The model must be isolated from the OS, terminal, files, arbitrary tools and
client configuration. Never attach to an unrestricted coding agent, shared
client or untrusted plugin. If these conditions are missing, stay with manual
packets. The socket permissions restrict other accounts. They cannot verify
which process under your account connected. There is no recipient authentication.

The optional startup picker is owner-only. Its access decision persists
even after a connection failure. Review the actual recipient and value.
Permission to request a value never suffices to send it.

Use one private, unsynced directory and one fresh endpoint per client. Run
the owner terminal independently. Verify the process, destination, consent
and preview for each release. Treat all suggested labels and text as untrusted.
Time and prompts may reveal whether evidence exists. The host may log approved
results. A copied answer cannot be revoked. Close the terminal session with
Ctrl-C when finished. Restart both sides for a new session. After a timeout
or disconnect check history locally before retrying any save.

The optional SDK belongs only in the trusted adapter environment. The core
engine requires no SDK. The synthetic harness supplies scripted decisions only
for its disposable vault. Never use scripted approvals for owner data.

### Optional macOS owner interface

The [local launcher](macos/README.md) runs as the current user. Protect the
app bundle and both environments as trusted code. A click starts a session
with the available keys. No biometric or password authentication is added.
Keep the screen private. Screen sharing, input automation, accessibility
tools and other processes on the account can observe or influence dialogs.
Stop before leaving the device. Reject unexpected prompts and verify the
recipient independently. No assistant may control the owner interface.

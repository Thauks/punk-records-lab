# Security scope

Synthetic evaluation only. The code has had no independent audit. Please report
issues privately to the maintainer with a minimal synthetic reproduction. Never
attach a real vault, key, terminal transcript or decrypted record.

## Trust boundaries

- Run trusted installed code, Git, OpenSSH and age on an isolated, encrypted
  owner device. Keep PATH, local Git metadata, clock, terminal, OS account and
  owner directory under exclusive control. Use a separate OS account or machine
  for assistants. A skill cannot sandbox an assistant with arbitrary shell access.
- The two private keys are independent **unencrypted files** in one mode-0700
  owner directory. Filesystem permissions provide no protection from that account.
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

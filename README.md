# Punk Records

**Keep your memory when you switch AI assistants.**

Punk Records stores facts and notes in an encrypted Git vault you control. Ask a question locally, check the evidence, then choose exactly what an assistant gets to see. The whole thing works offline, even if you never connect an AI.

[Run the demo](#run-the-demo) · [Try your own vault](docs/owner-guide.md) · [README for AI](README.ai.md) · [Security](SECURITY.md)

> **Development build · Synthetic preview**
> Use fictional data for now. The engine has yet to undergo independent security review. The default owner directory contains unencrypted private keys. You can [provide keys separately](docs/owner-guide.md#choose-key-custody). Keep the vault and owner files outside assistant workspaces and synced folders. See the [pilot results and remaining checks](docs/test.md#two-teams-one-answer--synthetic-pilot).

## What day do we meet?

Imagine you usually meet on Tuesday. On June 4, you learn the meeting moved to Thursday, effective June 1. The reason is private.

| You ask | Punk Records answers |
| --- | --- |
| What day do we meet now? | Thursday |
| Looking back, what day applied on June 2? | Thursday |
| What would you have told me on June 2? | Tuesday |
| Why did it change? | Insufficient approved evidence |

That third answer is why Punk Records keeps two dates. **When something became true** can differ from **when you learned it**. Corrections preserve both.

For a scheduling assistant, the entire approved answer can be this small.

```json
{"evidence":[{"text":"Thursday","cite":"98204d8a-6a33-4e7c-9e65-f173f9cd1202"}]}
```

You can trace that citation back to a source and signed revision on your machine. The assistant gets the day and a reference. The reason stays in your vault.

## Run the demo

Use macOS or Linux with Python 3.12+ including SQLite FTS5, Git 2.34+ with SSH signing, OpenSSH `ssh-keygen`, and [age and age-keygen v1.4.0](https://github.com/FiloSottile/age/releases/tag/v1.4.0) on your PATH. This preview checks the exact age version.

```sh
git clone https://github.com/Thauks/punk-records-lab.git
cd punk-records-lab
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -c requirements-dev.txt .
punk-records demo
```

The demo creates a temporary vault and disposable keys. It walks through the meeting change, reviews a Friday correction from a Markdown note, then restores the encrypted backup and checks the original citations. It cleans up when it exits. No API key, server or Obsidian installation required.

Look for this last line.

```text
Restore verified. All 19 records and three answers match.
```

## Ask in conversation

With the optional [local bridge and skill](docs/conversation.md), ask “When
does Blue meet?” Review the first answer privately. The assistant can cite
the approved day without getting the calendar or a key. “Move it to Friday”
opens a separate review. The new fact starts private. You can separately make it available for review next session without looking up a record ID.

Try the disposable walkthrough first. This preview needs a trusted tool-only
host. Keep using manual packets if your assistant has access to your files.

## Where to go next

| I want to… | Start here |
| --- | --- |
| Add a fact and decide who can see it | [Your first synthetic vault](docs/owner-guide.md#try-a-vault) |
| Edit selected notes in Obsidian | [Export and review Markdown](docs/owner-guide.md#edit-a-controlled-view) |
| Move to a new machine | [Back up the vault, state and keys](docs/owner-guide.md#recover-and-synchronize) |
| Give an assistant a question and evidence | [AI guide](README.ai.md) and [companion skill](skills/punk-records/SKILL.md) |
| See how it works | [Architecture](docs/architecture.md) and [measured results](docs/test.md#measured-results) |
| Work on the engine | [Contributing](CONTRIBUTING.md) and [roadmap](docs/roadmap.md) |

**Keep the owner directory separate.** The encrypted Git repository alone cannot recover your knowledge. [Reconcile permissions](docs/owner-guide.md#reconcile-restored-permissions) on a fresh restore. Protect a matching copy of the owner directory and any external keys separately. Keep exported Markdown private.

[Release notes](CHANGELOG.md) · [Known risks](SECURITY.md) · No software license has been selected.

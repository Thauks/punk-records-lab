# Punk Records

**Keep your memory when you switch AI assistants.**

Punk Records stores facts and notes in an encrypted Git vault you control. Ask a question locally, check the evidence, then choose exactly what an assistant gets to see. The core runs offline. Connecting an assistant is optional.

[Run the demo](#run-the-demo) · [Try a fictional vault](docs/owner-guide.md) · [README for AI](README.ai.md) · [Security](SECURITY.md)

> **Development build · Synthetic preview**
> **Use fictional data only.** Independent security and recovery checks remain
> [open](docs/test.md#two-teams-one-answer--synthetic-pilot). Keep the vault,
> owner state and keys outside assistant workspaces and synced folders.

## What day do we meet?

Imagine Team Blue usually meets on Tuesday. On June 4, you learn the meeting moved to Thursday, effective June 1. The reason is private.

| You ask | Punk Records answers |
| --- | --- |
| What day do we meet now? | Thursday |
| Looking back, what day applied on June 2? | Thursday |
| What would you have told me on June 2? | Tuesday |
| Why did it change? | Insufficient approved evidence |

That third answer is why Punk Records keeps two dates. **When something became true** can differ from **when you learned it**. Corrections preserve both.

With the [companion skill](skills/punk-records/SKILL.md), “Continue Atlas”
starts with the project's status. Punk Records ranks eligible matches locally.
You review the source. The assistant gets one approved fact with its citation
and scope. Ask for the reasoning separately if you need it.

For a [manual handoff](docs/owner-guide.md#manual-handoff), give the intended assistant
the approved evidence and a separate statement of what it covers.

> Assistant A, use this packet only for Team Blue’s meeting day on June 2, 2026
> at noon UTC, using what we knew on June 5, 2026 at noon UTC.

```json
{"evidence":[{"text":"Thursday","cite":"98204d8a-6a33-4e7c-9e65-f173f9cd1202"}]}
```

The day alone could fit several teams. The statement tells the assistant
which question it may answer. You can trace a real citation to its source
and signed revision locally. The private reason stays in the vault.

On macOS, try the [optional native launcher](macos/README.md) for guided setup and local review dialogs.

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

The [demo](examples/synthetic-vault/README.md) creates a temporary vault and disposable keys. It walks through the meeting change, reviews a Friday correction from a Markdown note, then restores the encrypted backup and checks the original citations. It cleans up when it exits. No API key, server or Obsidian installation required.

Look for this last line.

```text
Restore verified. All 19 records and three answers match.
```

## Create your first lab

After installation, leave the checkout. In a private, unsynced directory
outside any assistant workspace, run

```sh
punk-records setup
punk-records --lab punk-lab verify
```

Setup checks for missing tools, asks for confirmation and tests a disposable
restore before creating an empty `punk-lab`. Use fictional data only.
Use `punk-records --lab punk-lab backup` to start a [recovery drill](docs/owner-guide.md#recover-and-synchronize).
For a different folder or externally supplied keys, see the
[owner guide](docs/owner-guide.md#guided-setup).

## Ask in conversation

The optional [bridge setup](docs/conversation.md#connect-a-trusted-host-once)
generates the host settings and skill for you to review and import. Start
each session with `punk-records --lab punk-lab assist`. With the calendar
example, ask “When does Blue meet?” The owner reviews the source and answer in a private
terminal or the optional macOS launcher. The bridge sends the approved scope and cited value together.
You can allow one release or reuse the same answer for an identical request
for up to two minutes while permissions and time eligibility stay unchanged.

Already saved a fact privately? Use `punk-records --lab punk-lab assist --review-access`
or **Review access and start** on macOS. [Choose a recent fact](docs/conversation.md#start-with-a-private-fact)
and review access during the same unlock. No record ID is needed.

“Move it to Friday” proposes a correction. You decide locally.

- `save` keeps the change private.
- `save-review` saves privately, then asks whether this recipient may request
  the value later. Only `allow` grants that permission. A future release still
  needs review.

[Try the disposable walkthrough](docs/conversation.md#try-it-without-configuring-an-assistant)
without a model. Connect only a trusted host that isolates the model from
your files, shell and terminal. Otherwise use manual handoffs from a separate
owner environment.

## Who holds the keys?

You do. By default, the owner directory holds two unencrypted private files.
With [`--keys`](docs/owner-guide.md#choose-key-custody), you provide a separate
private directory. You handle unlocking and cleanup. Supply the age identity
alone for read-only inspection or include the SSH signing key for writing.
The engine needs readable files during use. Keep keys and their paths out
of chat and assistant settings.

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

[Release notes](CHANGELOG.md) · [Known risks](SECURITY.md)

## License

Punk Records is available under the [Apache License 2.0](LICENSE).
Using the software gives the project no rights to your vault contents.

# Punk Records for macOS

**Fictional data only.** This optional launcher runs a local AppKit interface
for one synthetic recipient, `assistant-demo`. Use a private, unlocked Mac.
It does not authenticate the client. A model with shell, file, accessibility
or screen access can defeat the separation. If you cannot isolate the host,
use the [manual handoff](../docs/owner-guide.md#manual-handoff).

## Install from a reviewed checkout

Use macOS with Apple Command Line Tools and Python 3.14 or Homebrew.
From the repository root run

```sh
bash macos/install.sh
```

The installer uses Homebrew for Python only if 3.14 is missing. It downloads
age 1.4.0 for your architecture, checks its SHA-256 and builds separate
owner and MCP environments in a new `~/Applications/Punk Records.app`.
Only the owner environment needs the optional Cocoa bindings.
This is a local build. There is no published Homebrew formula, signing
or notarization. Leave system protections enabled.

Keep the app in its original location because the environments use absolute
paths. To upgrade, quit and install at a fresh absolute path ending in
`.app` as the first installer argument. Keep the previous app until you
have verified the replacement. Removing the app leaves external labs intact.

## First run

1. Open **Punk Records** in Finder. Choose **New lab** and a private,
   unsynced parent outside Git and assistant workspaces. The app creates
   `punk-lab` after confirmation and a disposable recovery check. For an
   existing trusted lab choose **Open lab** and select the lab itself.
2. Generate disposable keys or select an external [test pair](../docs/owner-guide.md#choose-key-custody).
   Generated keys are readable in the owner directory. External keys stay
   with their owner and must be selected again at session start.
3. Choose **Prepare connection**. Review the generated `mcp.json` and
   [import the server entry and skill](../docs/conversation.md#connect-a-trusted-host-once)
   into an isolated tool-only host. Skip the terminal preparation command.
   The launcher checks for Claude Desktop locally. Detection cannot prove
   isolation. It never edits a host, sends a message or installs a plugin.
   Keep the lab private. Only import the server entry and the skill folder.

Use a short path for the Unix socket. To refresh after an upgrade, close
both sides and preserve the previous `link` directory under another name
before preparing a fresh connection. Update the host settings and skill.

## Daily use

For a previously saved private fact, choose **Review access and start**.
[Check the exact value and recipient](../docs/conversation.md#start-with-a-private-fact)
before allowing future requests. Cancelling stops startup. A permission
persists until revoked. Each new answer still needs review.

Otherwise choose **Start session** and connect the trusted client within two minutes.
This unlocks a single local session using your existing OS account and
available test keys. It adds no separate password check. Close the session
window to stop. Restart the host adapter and explicitly start another session
to reconnect. The 64-call limit and two-minute idle timeout still apply.

Try “Remember that Atlas uses Markdown.” Review the exact proposal. **Save
privately** stores it locally. **Save then review access** adds a separate
permission decision. Only approve a request if you recognize its destination
and scope. Each new release requires another review. **Repeat for 2 min**
covers only the same last request under the existing validity checks.
Return, denial or expiry cannot grant approval. Follow the buttons rather
than typing the terminal choices shown in the shared prompt text.

Check history after an interruption. [Backups, restore and reconciliation](../docs/owner-guide.md#recover-and-synchronize)
still use the owner CLI. In a terminal use the installed CLI with the bundled age tools.

```sh
res="$HOME/Applications/Punk Records.app/Contents/Resources"
export PATH="$res/age:$res/owner/bin:$PATH"
punk-records --lab punk-lab backup
```

Run this from the lab's parent directory. Protect the matching owner copy
and any external keys independently.

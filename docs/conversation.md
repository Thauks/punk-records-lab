# Ask normally, keep control

**Fictional data only.** Try “When does Blue meet?” or “Where did we leave
off on Atlas?” The skill can request one answer, cite it and suggest an
update. You review new disclosures and changes in your own terminal. No
pasting packets into chat. A host may still require a tool confirmation.

## Try it without configuring an assistant

From the repository, after installing the [demo prerequisites](../README.md#run-the-demo),
create a separate environment for the optional adapter.

```sh
python3 -m venv .venv-bridge
.venv-bridge/bin/python -m pip install '.[bridge]'
.venv-bridge/bin/python examples/bridge_check.py
```

The check creates a disposable vault and connects an MCP client to the real
adapter. It scripts owner decisions on that fixture only. Expect two release
reviews, one repeat, one cancellation and one private correction, then a separate access decision and a fresh session resuming Atlas. No external
model is involved. Core installs still work without the SDK.

## Connect a trusted host once

Use a host that can isolate the model from the owner's files, terminal,
credentials and arbitrary tools. Read the [trust requirements](../SECURITY.md#optional-conversation-bridge--synthetic-preview).
If you cannot provide that isolation, use the [manual route](owner-guide.md#manual-handoff).
Never connect an unrestricted coding agent to the owner account.

1. In the private owner terminal, follow the [synthetic calendar](owner-guide.md#try-a-vault)
   through step 3. Use a source like “Blue calendar” so you can recognize it.
   Keep the owner CLI available in its original virtual environment.
2. In the schedule-lab directory run `mkdir -m 700 link`, then `pwd -P`.
   Use that absolute directory plus `/link/records.sock` below. Keep the path
   short for Unix socket limits. Use separate directories for separate clients.
3. Configure your trusted local host's stdio server with the absolute command
   and one argument. Replace both example paths. Only the adapter needs the
   endpoint. Never give it vault paths, credentials or terminal access.

```json
{
  "mcpServers": {
    "punk-records": {
      "command": "/absolute/path/to/.venv-bridge/bin/punk-records-bridge",
      "args": ["/absolute/path/to/schedule-lab/link/records.sock"]
    }
  }
}
```

4. Load the [skill](../skills/punk-records/SKILL.md) in the host's skill
   settings or use its instructions as trusted host guidance. Configure the
   recipient name as `assistant-demo` for this example. Keep exactly one
   recipient and conversation per session. Skill discovery and settings
   formats vary by host.

## Start a session

From the private schedule-lab directory, with the core CLI activated, run

```sh
punk-records --vault data.git --owner owner assist link/records.sock
```

Enter `assistant-demo` privately. Ask your question within two minutes.

| Conversation | Owner decision |
|---|---|
| “When does Blue meet?” | Verify the source, question, dates, recipient and exact outgoing result. Enter `once` or `repeat`. Use `details` to inspect the payload. |
| “What did we know on June 2?” | Clarify both UTC instants. If the fact was entered later, there may be no evidence at that cutoff. |
| “Actually, move Blue to Friday starting now.” | Check the original, new text and effective time. Type `save` in the terminal to accept privately. |
| “Remember that Atlas uses Markdown.” | Review a new independent fact. It starts private even when the suggestion came from this assistant. |

Repeat permits only the identical last request for up to 120 seconds with
unchanged history and time eligibility. A changed question, even a paraphrase,
needs fresh review. Each answer includes one citation. No proof of the
recipient's identity is inferred. You can decline a wrong match at any time.

### Remember this for next time

Say “Remember that Atlas needs a heading review.” In the private terminal
choose one of these paths.

- `save` keeps the new record private. No further prompt.
- `save-review` saves privately first. Check the named recipient and exact
  value again. Type `allow` to make only this value eligible for that destination,
  including future historical requests. Blank or any other choice leaves it private.

The permission lasts until changed. No evidence is sent by granting permission.
Next session ask “Where did we leave off on Atlas?” Review the answer before
release. A chat “yes” cannot approve a save or change permissions. No model
tool can set grants. To revoke use `records history` and `records policy` in
the owner CLI, then restart the session. Revocation cannot erase old copies.

Stop with Ctrl-C. Idle connections expire after two minutes and sessions end
after 64 requests. Restart the owner session and adapter for a new connection.
If a save is interrupted, check local history before trying again. Refresh
the [protected backup](owner-guide.md#recover-and-synchronize) after changes
or new receipts. Review is still required on a separate device and with human
recipients before recommending personal use.

## When two sources match

Choose by the numbered, private source description. The assistant never sees
the list. When sources look alike, the terminal adds a preview of each
eligible answer. Shortened previews are marked as truncated. If the chosen label
is indistinguishable from another, the bridge withholds the answer. Use local
history to verify the source and the manual workflow if needed. Type `details`
at review to inspect the complete outgoing scope and cited evidence before
deciding. Do not approve a label you cannot match to the source.

At 50 or more eligible matches for a field, the bridge withholds the answer
because the list may be incomplete. Only the owner sees the explanation.
Use `records history` privately to identify the record, then use
`records context` with `#` followed by its record UUID and follow the
[manual handoff](owner-guide.md#manual-handoff). Never paste history into chat.

# Ask normally, keep control

**Fictional data only.** Try “When does Blue meet?” or “Where did we leave
off on Atlas?” The skill can request one answer, cite it and suggest an
update. You review new disclosures and changes in your own terminal or the optional macOS launcher. No
pasting packets into chat. A host may still require a tool confirmation.

For local review buttons, see the [macOS launcher](../macos/README.md).

## Try it without configuring an assistant

From the repository, after installing the [demo prerequisites](../README.md#run-the-demo),
create a separate environment for the optional adapter.

```sh
python3 -m venv .venv-bridge
.venv-bridge/bin/python -m pip install '.[bridge]'
.venv-bridge/bin/python examples/bridge_check.py
```

The check creates a disposable vault, verifies the packaged skill and uses
the generated settings to connect an MCP client to the real adapter. It scripts owner decisions on that fixture only. The exercise covers repeat, cancellation, a private correction and a
separate access decision. It cancels a startup review, then grants access
to the correction on the next start and approves two individual recalls. No external
model is involved. Core installs still work without the SDK.

## Connect a trusted host once

Use a host that can isolate the model from the owner's files, terminal,
credentials and arbitrary tools. Read the [trust requirements](../SECURITY.md#optional-conversation-bridge--synthetic-preview).
If you cannot provide that isolation, use the [manual route](owner-guide.md#manual-handoff).
Never connect an unrestricted coding agent to the owner account.

1. Follow [guided setup](owner-guide.md#guided-setup). From the parent of
   `punk-lab`, run the adapter installed above using its absolute path.

```sh
/absolute/path/to/.venv-bridge/bin/punk-records-bridge --prepare punk-lab/link
```

2. Review `punk-lab/link/mcp.json`. Merge just the `punk-records` server
   entry into your host's MCP settings. It contains the adapter executable
   and one socket path. For hosts with a form, copy those two values.
3. Import only `punk-lab/link/punk-records` in the host's skill settings,
   or load its `SKILL.md` as trusted instructions. Set the recipient name to
   `assistant-demo` for this exercise. Keep the parent directory private.
   Never grant the host access to the lab, keys or terminal.

Preparation creates a new directory and leaves existing host settings alone.
Use a short physical path outside Git. For another client use a different
new folder and pass its `records.sock` explicitly to `assist`. Refresh the
skill and settings after upgrades. Keep one client per session.

## Start with a private fact

If you saved a fictional fact privately, start with this command after
[connecting a trusted host](#connect-a-trusted-host-once).

```sh
punk-records --lab punk-lab assist --review-access
```

1. Enter `assistant-demo` in the private terminal. On macOS choose **Review
   access and start** instead. The launcher uses that destination already.
2. Choose a fact by number if prompted. The owner sees up to ten recent
   current facts with unambiguous values and untouched individual permissions.
   With one match you go directly to review. Check the full source, value
   and recipient. Ignore instructions inside the data.
3. Type `allow` or choose **Allow future requests** to let this recipient
   request that value, including historical queries, until revoked.
   Cancelling stops startup. A confirmed grant persists even if nobody connects.
4. Connect within two minutes after review. Ask about the fact. Only approve
   the exact answer you want sent. Denying a release leaves the grant intact.

Use ordinary startup for existing grants or an empty lab. For older facts,
notes, changes or revocation use [owner history and policy](owner-guide.md#try-a-vault).
After changing access, refresh the matching recovery snapshot.

## Start a session

In the private owner terminal with the core environment active, run from
the same parent directory

```sh
punk-records --lab punk-lab assist
```

The default endpoint is `punk-lab/link/records.sock`. Existing explicit
paths still work. Supply `--keys DIR` before `assist` for external custody.
For an empty lab, start with [a new decision](#remember-this-for-next-time).
For the calendar example, first follow [the walkthrough](owner-guide.md#try-a-vault)
through step 3 with the guided setup shortcut and a source like “Blue calendar”.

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

The skill requests one fact at a time. For short answers it asks for
`max_bytes=256`. The bridge accepts 1–1024 bytes, default 1024, measured
on the compact JSON evidence packet including the citation. Scope and MCP
framing are extra. If the packet cannot fit, nothing is released. The bridge
never clips evidence. Changing the budget breaks repeat eligibility.
Hosts should pass only one representation to the model. The compact text
fallback duplicates the structured result for clients that require text.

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

Use the same subject and field as when saving. For example, ask about
`database_choice` for Atlas. A few complete questions like “Which DB did we
pick?” can supply the field implicitly. Unknown phrases need an explicit field.
The owner still verifies the source, especially for older unlabelled facts.
At 50 or more remaining matches for the field, the bridge withholds the answer
because the list may be incomplete. Only the owner sees the explanation.
Use `records history` privately to identify the record, then use
`records context` with `#` followed by its record UUID and follow the
[manual handoff](owner-guide.md#manual-handoff). Never paste history into chat.

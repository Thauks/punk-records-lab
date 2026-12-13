# Challenge integration

Issues 1–11 have regression coverage or reproducible diagnostics. Issues 12–14
add signer-free inspection, owner handoff review and explicit restore reconciliation.
Issue 15 ties them together in tests/test_journey.py. See docs/test.md for
measurements and limitations. Run the full suite, demo, intent and depth
benchmarks before changing the contract.

Still open for independent verification: a witnessed recovery on a second
device (#12), two-person handoff review (#13), a disposable Obsidian GUI
drill and a separate security assessment. Do not treat synthetic approval
or local recovery as evidence of external delivery or current global policy.
No release or licensing change is implied.

For #12, explicit reader mode now denies a profile containing `sign`.
Automatic and explicit signer-free inspection both passed search and
mutation checks. Local Ruff checks passed, pytest passed 68 tests in
17.11 s and the demo restored 19 records with three matching answers.
The depth drill passed at 1, 10 and 100 commits. Intent still missed
both paraphrases. The profile check cannot certify independent custody.

The conversation pilot uses two optional tools. Run examples/bridge_check.py
with the bridge extra and read docs/conversation.md. Both exact calendar
paraphrases now pass the intent diagnostic. Independent host isolation and
human usability remain unverified. Keep all trials synthetic.

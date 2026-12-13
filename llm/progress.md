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

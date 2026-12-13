# Contributor instructions

Build a portable, offline, single-owner knowledge engine. Use English, typed
Python 3.12+, small patches and synthetic data only. Read docs/concept.md,
docs/architecture.md, docs/test.md and llm/{context,decisions,progress}.md
before changing behavior. Use the [code map](docs/implementation.md) to find existing code.
Follow [CONTRIBUTING.md](CONTRIBUTING.md).

## Every change

1. Identify the existing owner of the behavior and its callers. State what
   should stay unchanged. Reuse a working path, remove superseded logic and
   avoid speculative abstractions. Preserve compatibility or explain migration.
2. Reproduce a defect before fixing it. Add a regression test. For new behavior
   exercise the normal case, denial, stale state and recovery where relevant.
   Never replace a failing expectation just to get a green check.
3. Review README.md, README.ai.md, the skill, demo and affected guides against
   the final diff. Update affected material in the same PR. Follow the impact
   table in CONTRIBUTING.md. Keep llm/ current at milestones. Link to the
   canonical decision instead of copying instructions.
4. Run the applicable checks in CONTRIBUTING.md. Review the complete diff
   again for duplication, unused paths, unnecessary dependencies and misleading
   claims. Report actual results, limitations and outstanding gates.
5. Use the repository PR template even when creating a PR programmatically.
   Fill the review yourself. Explain unchanged tests or docs. Fix failed checks
   at their source. Never bypass checks, weaken limits or suppress a finding
   just to merge. Verify the exact tested head before promotion.

## Boundaries

Keep personal repositories, real plaintext, credentials and model access
outside the lab. Use only the synthetic harness for bridge tests. Never give
a model keys, a shell or owner approval. Keep providers optional and owner
controlled. Record trust, format or dependency decisions in docs/decisions.
Keep independent checks open until independently verified.

Never push, deploy or select a license without explicit owner instruction.

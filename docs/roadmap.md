# Release path

1. Repeat the hosted Linux checks on release candidates and recover on an independently provisioned
   machine. Independently evaluate the [macOS launcher](../macos/README.md), a disposable Obsidian profile and hosted private Git transport.
2. Review key custody, signing trust, hostile filesystem races, crash consistency,
   credential redaction, policy composition and freshness with independent reviewers.
3. Expand the small [intent diagnostic](test.md#history-depth-and-broad-matching)
   beyond calendar questions. Measure any proposed optimization against the
   existing depth benchmark. Validate host isolation and human handoffs before
   extending the optional bridge.
4. Confirm release criteria with the owner before distribution.

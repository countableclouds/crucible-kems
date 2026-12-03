# Public source scope

This distribution contains the eight-family catalogue and construction
specifications, native adapters, pinned build/check recipes, required reference
code and parameter data, generic measurement instruments, and source tests.
It supports inspection, implementation contributions and new local experiments.

It starts with a reviewed source snapshot rather than the private working
archive's commit history. Historical measurement collections, generated report
collections, private research and participant attacks are not included. Neither
`upstream/SNAPSHOT.json` nor the old solver scripts are part of this source scope.
The included `upstream/` subset supplies specific implementation/reference inputs;
the directory name is not a separate license grant.

`SOURCE-PROVENANCE.json` identifies the initial public import. Later public Git
commits record subsequent changes; that initial receipt is not rewritten to
pretend the imported bytes were different.

Use `python3 scripts/check_source.py` for this distribution's validation scope.
Native conformance checks and measurements are explicit additional commands in
[REPRODUCING.md](REPRODUCING.md). A source check is not a claim that all historical
experiments passed or that every research construction has complete conformance
evidence. [IMPLEMENTATION-CHOICES.md](IMPLEMENTATION-CHOICES.md) records the useful
anchors and remaining gaps.

New local evaluations produce their own source snapshots, receipts and portable
dashboards in a caller-selected directory. Retain those complete bundles when
sharing results. Included machine declarations are historical operator-supplied
context, not access to a reference worker or independently attested measurements.

The guarded publication workflow is retained for source inspection and workflow
closure. This checkout supplies no authority or credentials to publish to the
hosted Crucible service. Local measurement and source contributions do not need
that integration. Licensing and copied-source attribution are described in
[LICENSING.md](LICENSING.md) and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

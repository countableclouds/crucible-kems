# Contribute a scheme or implementation

Bug fixes, clearer documentation, tests, and practical implementation improvements
are welcome as issues or pull requests. Give a small reproducible example where
possible. You can work on the source and measure it locally without a beta account.

For a new construction or a change to its scientific specification, start with a
Crucible research note and submit its exact saved revision for review. **An
implementation pull request is welcome, but optional.** Useful code and
reproducible evidence can make a proposal easier to assess; having a PR is not
itself a scientific merit criterion.

An improvement to an existing implementation can start directly with a PR that
identifies the existing construction. Preserving its mathematical behavior does
not require proposing it again as a new scheme.

The website remains the place for beta publication requests, review decisions and
numerical attack submissions. Repository access is separate from beta membership.
This repository does not automatically import or publicly share those records.
Bring cleared changes through a new public branch or PR. Do not merge a private
archive branch into this repository: its earlier history would become public too.

## Make the implementation handoff precise

Supply what is known and identify open questions. Use the existing specification
fields and note sections; no second form is required.

| Explain in the proposal | Where an implementation uses it |
|---|---|
| Setup, KeyGen, Encaps, Decaps, helpers and invalid-input behavior | Native adapter, validation and rejection paths |
| Parameter names/types, admissible combinations, sampling and reused values | Construction domain and exact configuration identities |
| Complete public/private key, ciphertext and shared-secret formats; KDF framing | Codec declarations and serialized operation boundaries |
| Correctness claim, probability space, coverage and unproved premises | Mathematical claim, separate from implementation tests |
| Security game, known attacks, units, assumptions and closest prior work | Scientific review and theoretical curves; not timing-to-bits conversion |
| Natural configurations and an initial progression, where applicable | Versioned stage route, independent of configuration identities |
| Reference/KAT vectors, malformed-input cases, independent comparisons | Conformance checks; round trips alone are insufficient |
| Code/commit if available, dependency versions, build/test commands, licensing | Reproducible source/build closure and attribution |
| Setup, caching, key reuse, expected byte/time/memory costs and their source | Measurement profile and feasibility check |

Unknowns are acceptable in an early proposal. Runnable numerical challenges need
the relevant gaps resolved and their actual implementation reviewed. A template,
passed round trip or benchmark does not prove the scheme. See [AUTHORING.md](docs/AUTHORING.md)
and [FEASIBILITY.md](docs/FEASIBILITY.md) for the package and bounded resource checks.

## Optional implementation PR

1. Fork the repository and work on a branch. For a new construction,
   start with `python3 -m crucible_schemes init my-kem --name "My KEM"`.
   The scaffold is deliberately incomplete, not an approved scheme.
2. Identify the existing construction or proposal and exact specification revision/hash. In a public PR,
   include only material cleared for public sharing; do not copy private notes,
   beta attacks, credentials or sampled private keys.
3. Follow the authoring guide. If only the implementation improves, retain the
   construction identity and give the implementation a new version. Changes to
   mathematical behavior, randomness distributions, encodings, KDF or accepted
   inputs need construction review and a new identity when those semantics change.
   A faster way to compute the same operation is an implementation improvement.
   Never edit archived evidence to match new code.
4. Include focused conformance tests and build/run instructions. State which costs
   are measured, estimated, missing or supplied by an earlier implementation.
   Give exact source identities, not just a moving branch URL.
   Use the [implementation review](docs/IMPLEMENTATION-CHOICES.md) to distinguish
   the published anchor, research variant and optimization/provider choices.
5. Run the checks below. Maintainers can arrange trusted reference measurements;
   contributors need not repeat the full matrix for a normal code PR.

Link the optional PR in the website specification's `references`. When supplying
code, use `implementation` to identify the exact source artifact and its hash;
a PR URL alone is not a frozen implementation. Both routes need the same review.
Approval, merging and making a live challenge available are distinct events.

## Practical improvements, proportionate review

PRs can improve speed, memory use or portability while preserving the scheme's
specified behavior and guarantees. Include focused tests, comparable measurements
for performance claims, and any tradeoffs. Prefer practical gains with modest
maintenance cost; review and benchmarking should be proportionate to the change.

## Check a change

From a source checkout, with Python 3.12+, Clang selected as `cc`, and Node.js
available for the dashboard check. The native runner uses a fixed executable
search path; setting `CC=clang` or prepending a shell-only compiler directory does
not select its compiler. See the [toolchain setup](docs/REPRODUCING.md#toolchain-setup).

```sh
python3 -m crucible_schemes validate
python3 scripts/check_source.py
node scripts/check_dashboard_model.js website/resource-dashboard.html
```

Use focused tests while iterating. Source checks explicitly separate tests that
need the private historical archive; see [source scope](docs/SOURCE-SCOPE.md).
New measurements should use a new output directory and preserve their own receipts.

Ordinary PR checks have no publication credentials. Resource measurements execute
code and need an appropriate isolated, trusted worker after source review.
Publication of reviewed results is an explicit maintainer action; it does not
execute participant attack submissions.

Original contributions use the project MIT license. Identify any copied or adapted
third-party material and preserve its notices; see [licensing](docs/LICENSING.md).
For vulnerabilities affecting software or hosted data, use
[private security reporting](SECURITY.md), not a public issue containing secrets.

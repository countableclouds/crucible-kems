# Crucible schemes

Inspect cryptographic constructions, reproduce their resource costs, and improve
their implementations.

This is the implementation and measurement workbench for the key encapsulation
mechanisms (KEMs) studied on [Crucible](https://crucible.fail). Each construction
connects a precise specification and parameter choices to executable code and
measurements that retain their source, build and machine identities.

It is research software. Published parameter sets and experimental progressions
are labelled separately; neither inclusion nor a successful benchmark establishes
production readiness.

| What would you like to do? | Start here |
|---|---|
| Understand the implementations | [The scheme families](docs/IMPLEMENTATION-CHOICES.md), with standards, research variants and known gaps |
| Measure one parameter choice | [Build, run and generate graphs](docs/WORKFLOW.md#one-configuration-on-your-computer) on your own computer |
| Improve or add code | [Contributing](CONTRIBUTING.md): implementation improvements can start with a PR; new scientific proposals use Crucible's review process |

Source inspection and local measurements need no Crucible account. The website
has a separate registration and review process.

## The measurement model

We measure complete native KeyGen, Encaps and Decaps operations, including their
sampling, arithmetic, validation and encoding. Python orchestration is outside the
timed intervals. Public-key, ciphertext and setup costs use the complete primitive
encodings. Memory instruments report separate process, stack and heap quantities.

| Website comparisons | Scope |
|---|---|
| Platform | One approved Linux VM profile with CPU affinity, OS, toolchain and dependencies recorded |
| Execution | One native, single-threaded job at a time across the reviewed catalogue |
| Timing | Five workers with twenty measured exchanges each. First calls and warmups stay separate |
| Memory | Five process peak RSS samples per operation. Stack and heap estimates are separate experiments |
| Review | Stability checks across boots, fresh measurements, offline reconstruction and a website review |

For a website refresh follow [the reference campaign](docs/PUBLICATION.md).
A change to the machine or toolchain needs a new profile and qualification.
Keep earlier reports under their original machine identities and dates.
The historical Apple M5 guest and GitHub-hosted diagnostics can help reproduce
an observation on those machines. Only a complete, reviewed comparison from
the designated VM can replace the website's resource graphs. You can also run
the same operation measurements on your own machine under its own identity.

See [measurement boundaries](docs/MEASUREMENT-PROFILES.md) and
[resource decisions](docs/RESOURCE-DECISIONS.md).

## Start with one scheme

From this source checkout, with Python 3.12 or newer:

```sh
python3 -m crucible_schemes list
python3 -m crucible_schemes show ml-kem --release fips203-oqs016-v1
python3 -m crucible_schemes costs ml-kem --release fips203-oqs016-v1 \
  --configuration ml-kem-fips203-oqs016-v1-ml-kem-512
python3 -m crucible_schemes validate
```

These commands inspect declarations without compiling or executing cryptography.
Select the release explicitly: each family's default is its research progression,
which can differ from a published standard. A stage is a position on that
progression; the parameter tuple identifies the actual configuration.

To run an implementation and produce graphs, follow the
[one-configuration workflow](docs/WORKFLOW.md#one-configuration-on-your-computer).
It uses pinned dependency builds, the standard timing plan and your own hardware.
The resulting dashboard includes its data and opens without a server. Use
`report-evaluation` to redraw saved results without measuring again.

## Contribute

New constructions start with a research proposal; an accompanying implementation
PR is welcome and optional. An existing implementation can be improved directly
through a PR. Preserve its specified behavior and include focused tests and evidence
for claimed gains. Practical improvements should justify their maintenance cost.

See [contributing](CONTRIBUTING.md) and [the documentation index](docs/README.md).
The catalogue covers finite-field DH, RSA, elliptic-curve DH, ML-KEM, FrodoKEM,
Streamlined NTRU Prime, HQC, Classic McEliece, MR39,
[CSIDH-KEM](schemes/csidh-kem/README.md) and [QFESTA](schemes/qfesta-kem/README.md).
The catalogue distinguishes published constructions from research variants.

Run the source checks with the documented Clang toolchain and Node.js installed:

```sh
python3 scripts/check_source.py
node scripts/check_dashboard_model.js website/resource-dashboard.html
```

The [source scope](docs/SOURCE-SCOPE.md) explains the explicitly separate historical
archive checks. Ordinary pull-request CI has no website publication authority.

See [comparable resource measurements](docs/PUBLICATION.md) for the
operator-run reference VM campaign. GitHub-hosted measurements are
diagnostics. Website comparisons require an independently audited cohort
and a reviewed website release.

| Directory | Contents |
|---|---|
| `schemes/` | Specifications, parameter domains, stages and implementation identities |
| `implementations/` | Native adapters and reference ports |
| `crucible_schemes/` | CLI, validation, measurement and reporting |
| `scripts/` | Pinned builders, conformance checks and automation |
| `tests/`, `evaluation/` | Source tests and versioned measurement instruments |

Beta attack submissions remain on Crucible's website. This source distribution
contains no participant attack archive or inherited private repository history.
Original project code uses the [MIT License](LICENSE); see
[third-party notices](docs/THIRD-PARTY-NOTICES.md) for external components and fixtures.
For software vulnerabilities, see [security reporting](SECURITY.md).

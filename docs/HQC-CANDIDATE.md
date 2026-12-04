# Candidate HQC progression

`hqc/staged-v51-research-v4`, implementation `reference-v1`, adds the 67-point
HQC v5.1 progression as an explicit research candidate. The default remains
`modeled-research-v3`; no website publication binding is added. The new source
must not be used to relabel measurements of that older construction.

The exact specification fixes the ring, weights, shortened Reed–Solomon and
repeated Reed–Muller parameters, encoding and implicit rejection. The last point
matches HQC v5.1 HQC-1. Earlier points are research parameters, with shorter
messages and correspondingly easy attacks at the small end. A 32-byte KEM output
does not turn a short message into a 256-bit secret.

Decapsulation regenerates the PKE keypair from the 32-byte private seed on every
call. The operation API neither caches this expansion nor omits its cost.
OpenSSL supplies fresh randomness; deterministic inputs exist only in tests.

Qualification commands (fresh output directories):

```sh
python3 scripts/prepare_hqc_source.py --output .local/hqc-source
python3 scripts/build_openssl.py --archive /path/to/openssl-3.6.3.tar.gz --output .local/hqc-openssl
python3 scripts/check_hqc_staged.py --source .local/hqc-source --dependency .local/hqc-openssl/artifact.json --output .local/hqc-check --sanitizers address,undefined
```

The builder verifies the OpenSSL archive/library identity and all 28 upstream
Git objects, specializes only the documented parameters/tables/API sizes, and
records generated source and compiler identities. Qualification materializes
the real operation adapter for each tuple. It compares deterministic calls
with upstream calls, verifies exact implicit rejection and invalid-input
handling, and separately exercises the real entropy provider. The Linux
workflow collects functional evidence only: it does not benchmark, publish
graphs, change defaults or grant admission.

All 67 tuples passed on macOS arm64 with UBSan and on Linux x86_64 with ASan
and UBSan. [Linux functional run 47285892931](https://github.com/countableclouds/crucible-kems/actions/runs/47285892931)
retains the per-configuration evidence. Its 67 build receipts, generated-source
hashes and test identities were independently checked after download; see
`docs/evidence/hqc-candidate-linux-20261204.json`.

All algorithm and parameter bytes match the earlier scientific builds that
passed independent Reed–Solomon/Reed–Muller encoding and binary-ring checks.
The only nonendpoint header difference is the research display label. At the
endpoint, that lineage retains the upstream 100 known-answer cases and the
published numeric parameters/tables. These finite checks do not prove the
upstream program or its failure model, and do not certify constant-time code.

Correctness remains explicit: the first ten points have a deterministic bound;
the intermediate modeled bounds depend on the stated hypotheses. The endpoint
uses the authors' modeled failure bound of approximately 2^-127.9. This is not a
proof of actual failure above 2^-128, and this candidate grants no correctness
exception. The exact specification still requires review before admission.

Pinned source additions affect future producer fingerprints. They do not modify
any immutable ongoing measurement plan or existing report. Coordinate adoption
with the reference-worker owner, and collect fresh data under the new exact
construction and implementation identities. Use an uninstrumented build for
resources; the sanitizer binaries are functional evidence only. Correctness
review, website/runtime admission and publication remain separate gates.

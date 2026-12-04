# Rate-scaled Classic McEliece candidate

`classic-mceliece/rate-research-v2`, implementation `reference-v1`, adds 63 exact
configurations. It preserves the old construction and default. Registering the
candidate does not change website admission or publication bindings.

The error weight runs from 2 through 64. For each weight, the field is the
smallest one that can hold a byte-aligned code at approximately the published
348864 code rate. The endpoint is exactly `(m,n,t)=(12,3488,64)`; the smaller
configurations are project-defined research parameters. Neither their ordinal
nor the endpoint name is a claim about contemporary security bits. Low-degree
structural attacks must be considered alongside generic syndrome decoding.

The implementation follows the non-f, non-pc, narrowly decoded KEM. It samples
the secret polynomial through the specified seeded extension-field procedure,
rejects duplicate permutation tickets and singular systematic blocks, and
samples an exact-weight error without repairing duplicates. Each sampling
routine has a 256-attempt limit; exhaustion is an explicit aborted operation,
not an honest decryption failure or a fabricated successful sample.

The private key contains the successful seed, fixed non-f pivot marker,
canonical field coefficients, canonical Benes control bits and fallback string.
The field coefficient width is `ceil(m/8)`, while the seed sampler still consumes
two bytes per coefficient. Every public matrix row and ciphertext has its own
canonical padding. Decapsulation reconstructs the support and decodes on each
call; it carries no hidden per-key preparation between operations.

The exact mathematical agreement claim comes from the binary Goppa distance
bound and checked exact-weight decoding. Finite implementation tests support
conformance; they do not constitute a proof of the C program. This portable
implementation also carries no constant-time certification or claim of optimal
performance. Measurements must name this exact implementation.

Local verification covers all 63 configurations against the independent Python
reference, including exact seeded public bytes, three encapsulation transcripts,
support reconstruction and implicit rejection. The common ABI and real entropy
provider were exercised for every configuration. The final producer packages
were checked at all field transitions and the published endpoint. Linux ASan
and UBSan qualification then passed all 63 configurations at source
`51ab0b138ebbe9f849f94f61980594c3ae0b27d0` in workflow run `47289232320`.
The downloaded receipts were checked against the exact specification, adapter,
ABI, checker and all 63 generated source inventories. The sanitized summary is
in `docs/evidence/mceliece-candidate-linux-20261204.json`.

The endpoint checker separately compiles the unchanged published algorithm
sources, using identified test SHAKE/entropy and platform shims. Three complete
public-key, private-key, ciphertext and shared-secret transcripts match the new
core exactly. These are synthetic equivalence fixtures, not official NIST KATs.

```sh
python3 scripts/prepare_mceliece_source.py --output .local/mceliece-source
python3 scripts/build_openssl.py --archive /path/to/openssl-3.6.3.tar.gz --output .local/mceliece-openssl
python3 scripts/check_mceliece_rate.py --source .local/mceliece-source --openssl .local/mceliece-openssl/artifact.json --output .local/mceliece-check --sanitizers address,undefined
python3 scripts/check_mceliece_endpoint.py --source .local/mceliece-source --artifact .local/mceliece-check/t64/artifact.json --output .local/mceliece-endpoint
```

Use an uninstrumented `build_mceliece_rate.py` build for resource collection,
after qualification and coordination with the reference-worker owner. This
branch adds no timing or memory report, numerical attack estimate, new default,
or permission to relabel curves from the older length-only construction.

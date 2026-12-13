# Choosing an implementation

Select the construction release, parameter tuple and implementation before
comparing performance. A family name does not establish equal security, wire
compatibility or equal optimization effort. `reference-v1` is a local revision
identifier, not a promise of portable C or constant-time behavior.

Use complete published parameter sets with their pinned upstream implementations
as practical anchors. Research constructions make smaller parameters available
for investigation. Their resource curves describe those particular constructions.

| Family | Included choices | Interpretation and checks |
|---|---|---|
| Finite-field DH | Release `7`, including the fixed-public-context Montgomery alternative | A custom subgroup/exponent/KDF construction using OpenSSL arithmetic. Use `check_dh_native.py` for the selected implementation; it is not a standard DH protocol. |
| RSA | Release `5` follows the RFC 9690 encapsulation/KDF3 construction; release `4` retains a different research sampler and hash transform | Select `--release 5` explicitly; the registry default is still `4`. `check_rsa_v5_native.py` checks public fixtures, an independent integer/hash oracle and prime-screen cases. The native port is not a hardened, CRT-optimized RSA service. |
| Elliptic-curve DH | Release `1`: RFC 9180 DHKEM(X25519, HKDF-SHA256); `curve-compressed-v2`: custom Weierstrass curves | The custom route is not smaller X25519. `check_ec_native.py` checks the research curve proofs, exchanges and malformed points. |
| ML-KEM | `fips203-oqs016-v1`: complete published sets through liboqs; `compressed-research-v4`: parameterized C/NTT research port | Reduced degrees/message spaces and separated hash domains are distinct from FIPS 203 sets. `check_module_native.py` includes endpoint comparisons with liboqs; those comparisons do not standardize smaller tuples. |
| FrodoKEM | `salted-oqs016-v1`: published salted SHAKE sets; `anchor-research-v3`: parameterized upstream C core | Research dimensions run from 8 to 640 with explicit noise/encoding choices. `check_frodo_native.py` compares with the Python specification. Successful samples do not prove a failure-probability bound. |
| Streamlined NTRU Prime | Release `1`: pinned upstream sntrup761 through liboqs; release `3`: older parameterized reference core with adapted uniform samplers | The 27 research tuples end at p=653 and are not subdivisions of sntrup761. `check_sntrup_native.py` uses a separate arithmetic/encoding oracle. Keep the exact sampler and transform identity. |
| HQC | Three published sets through liboqs; 66 specialized research tuples | `check_code_endpoints.py` can compare the complete research endpoint transcript against an upstream known answer. Independent conformance checks for reduced-tuple codecs remain an open priority; endpoint agreement does not prove their failure estimates. |
| Classic McEliece | Five published sets through liboqs; a research route varying n from 840 to 3488 with m=12, t=64 | Endpoint checks are available. Independent reduced-tuple conformance, including sampler boundaries and duplicate handling, remains an open priority. Constant ciphertext length can follow from this parameterization. |
| MR39 shared-support MinRank | Ten seeded profiles in `mr39-ladder-v1`, with binary matrix sides 9 through 81 | The native adapter reproduces the revision 4 transcript across all ten profiles. Concrete hardness is unestimated. See the [MR39 package](../schemes/mr39/README.md). |
| CSIDH-KEM | One more odd prime at each of 64 levels in `csidh-action-v1` | The variable-time C adapter is checked against independent full-point Sage/PARI vectors. Passive research challenges only. See the [CSIDH package](../schemes/csidh-kem/README.md). |

These checkers are supplied as reproducible tools; this source distribution does
not include a historical results archive. Run the relevant checks against your
own built artifacts. Upstream library KATs establish useful version/encoding
evidence, separately from adapter checks and mathematical correctness claims.

The liboqs recipe requests `OQS_OPT_TARGET=generic`, `OQS_DIST_BUILD=OFF` and
`OQS_USE_OPENSSL=OFF`. **Generic does not mean portable C:** ARM crypto instructions
and algorithm-specific assembly may be enabled. New build receipts retain the
effective configuration, compiler and translation-unit recipes. OpenSSL-based
ports have a different provider stack. A shared `-O3` flag does not equalize them.

For a replacement, preserve distributions, encodings, validation and KDF framing;
register a new implementation revision and compare against an independent oracle
where possible. Changed mathematical behavior needs a new construction identity.
Use fresh repeated comparisons for a speedup claim, and keep preparation and
memory costs visible. Timing alone establishes no side-channel property.

See [REPRODUCING.md](REPRODUCING.md), [AUTHORING.md](AUTHORING.md) and
[COMPARISON.md](COMPARISON.md).

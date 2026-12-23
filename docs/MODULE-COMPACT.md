# Proposal for compact-transform-v1

**Decision requested** · Register an opt-in implementation for `ml-kem@compressed-research-v4`. Keep `reference-v1` as the default. The separate `fips203-oqs016-v1` construction continues to use its own roster. This change introduces no new scheme, parameter, public encoding or protocol.

## Why test this implementation

The [existing adapter](../implementations/module_research_adapter.c) implements six degrees in one portable path. The [candidate](../implementations/module_compact_adapter.c) keeps that path and makes four operations cheaper to express.

* During `ce_open`, fetch the four public OpenSSL digest methods once and derive the fixed inverse transform scale. Release all method handles at close and on partial initialization failure. Every digest operation uses a fresh context. There is no key, transcript or randomness cache.
* Use unsigned 32-bit intermediates in the transform. Coefficients and factors enter each step in the interval from 0 through 3328. Adding the modulus before subtraction prevents unsigned underflow. The largest intermediate is bounded by `(2*3329-1)*(3329-1)`, well below the 32-bit limit. For a sum or offset difference already in [0, 2q), subtract a single modulus under an unsigned mask. Products still use a general remainder. The source test compares every one of the 6,658 possible inputs of this helper with the general remainder. The reference implementation remains the comparison oracle.
* Use a 768-byte local buffer for the common public matrix expansion prefix. The longer path keeps allocation, retry cap, byte order, offsets and rejection rules. This trades heap traffic for stack use. Measure the stack effect explicitly.
* Cleanse additional temporary seed and coin buffers on the existing return paths. The original input checks, entropy source and implicit rejection logic remain in force.

The implementation derives from the in-tree code. No new third-party code or dependency is introduced by this patch.

## Review and reproduction

Build pinned OpenSSL and liboqs artifacts as described in [reproduction instructions](REPRODUCING.md). In a new directory per output, run from the repo root.

```sh
for provider in reference-v1 compact-transform-v1
do
  python3 -B scripts/check_module_native.py --implementation "$provider" \
    --dependency "$OPENSSL_ARTIFACT" --oqs-dependency "$OQS_ARTIFACT" \
    --output "$RESULTS/check-$provider"
done
```

The checker binds the selected source inventory and refuses optimized Python mode. It checks five fixed-coin transcripts at each degree against the preserved independent specification, including the public and private key bytes, ciphertext and shared secret. It also runs malformed-input, rejection and capacity checks. Only degree 256 has the additional independent liboqs comparison. The source suite also checks round-trip transforms at all six degrees. A test-only digest stub exercises the stack-to-heap transition after 255 accepted coefficients, the expansion cap and a failed second digest. Review of secret-dependent behavior remains open.

## Why the draft changed

The first revision at `347f4c7` used a general remainder for both sums and products. A diagnostic raised a key-generation concern at degree 256. That led to the bounded sum change above. The implementation descriptor now has a new source digest. Use the exact descriptor and commit for each comparison. Results from the earlier revision cannot describe this one.

The mask expresses unsigned arithmetic in C. Inspect the generated code on each target before drawing conclusions about instruction selection or timing behavior.

## Acceptance gates

Require all six settings to pass both providers' byte checks and bidirectional worker interoperability. Inspect the source diff, including the method fetch lifecycle and larger stack buffer. Measure first call, initialization and each warm operation separately on an identified, matching Linux VM. Preserve all settings and adverse results. Keep the control if gains vanish under balanced ordering or the extra stack or cold-start cost breaches a relevant deployment budget. Benchmark admission is separate from production assurance. This research adapter makes no constant-time claim.

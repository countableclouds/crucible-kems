# Proposal for byte-codec-v1

**Decision requested** · Register an opt-in implementation for `mr39@mr39-ladder-v1`. Keep `native-v1` as the default across all ten profiles. This is a serializer change within the existing scheme and wire format.

## Why test this implementation

The [original adapter](../implementations/mr39_adapter.c) appends one bit at a time. The [candidate](../implementations/mr39_bytes_adapter.c) appends full bytes with a carry for unaligned destinations. A final partial byte is masked. A carry byte is written only when the remaining bits cross the boundary. Surrounding fields are preserved by OR into the same cleared destination range required by the original helper.

The 39-bit field helpers gather and scatter explicitly ordered bytes. The greatest occupied span is 46 bits at a seven-bit displacement, so a 64-bit unsigned temporary suffices. Byte accesses avoid unaligned word loads and machine endianness assumptions. The field encoder, decoder, hashing, private randomness, sampling limits, validation and error returns remain the original implementation. This is local code with no new dependency.

Most savings should occur when serializing generated keys and ciphertext. Decapsulation uses little of the changed packing path and must be reviewed separately. There is no setup work shifted across the measurement boundary.

## Review and reproduction

Use a pinned OpenSSL artifact as described in [reproduction instructions](REPRODUCING.md). Run from the repo root.

```sh
python3 -B scripts/check_mr39_providers.py --dependency "$OPENSSL_ARTIFACT" \
  --output "$RESULTS/mr39-plain"
python3 -B scripts/check_mr39_providers.py --dependency "$OPENSSL_ARTIFACT" \
  --sanitizers undefined --output "$RESULTS/mr39-ubsan"
python3 -B scripts/check_mr39_providers.py --dependency "$OPENSSL_ARTIFACT" \
  --sanitizers address,undefined --output "$RESULTS/mr39-asan"
```

The source suite runs the candidate codec and transcript against the system libcrypto. On Linux the same checks run with AddressSanitizer and UndefinedBehaviorSanitizer. Run the commands above separately to bind evidence to the pinned dependency.

The deterministic tape remains confined to conformance binaries. Both providers must match the [existing pinned transcript](../tests/test_mr39.py). An additional [independent bit-loop oracle](../tests/fixtures/mr39/byte_codec.c) checks widths 1 through 3360 at all eight offsets, preserves neighboring bits, and checks 8192 field values including boundary values. One test count denotes one width and offset combination. The production wrapper never imports the test fixture.

## Acceptance gates

Require both transcript checks, sanitizer results on a compatible host, and bidirectional worker exchanges at all ten settings. Review optimized compiler output, including the permitted final-byte accesses. Compare all three phases independently on the same identified Linux VM. Registering this candidate does not authorize replacing the default. Retain the control if an operation regresses materially or gains fail to replicate. The existing implementation is variable-time. This change supplies no production side-channel assurance.

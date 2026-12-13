# CSIDH-KEM

Alice and Bob start on the same elliptic curve. Each chooses a private sequence
of isogenies and sends the curve they reach. Following Alice’s steps from Bob’s
curve leads to the same place as following Bob’s steps from Alice’s curve. They
hash that shared curve with both public curves to obtain a 32-byte key.

The challenge gives you the public key and ciphertext. Recover the key from
one honest exchange. The [specification](constructions/csidh-action-v1/specification.txt)
defines the field, the action, the exact bytes and the limits on sampling.
Level 1 uses 11 odd primes. Each level adds one, up to 74 at level 64.
The count measures the size of the parameter set. Some early levels are
deliberately small. Concrete recovery costs across the route remain uncalibrated.

[Distribution checks](DISTRIBUTION.md) show that every class occurs at the
first three levels. At the final level there are fewer exponent vectors than
classes. The analysis includes a reproducible count for each early level.

## Scope and credits

This research profile builds on [CSIDH](https://joostrenes.nl/publications/csidh.pdf),
[christine’s proposal](https://crucible.fail/#notebook?note=1bf126fd-f268-4511-a551-12a71e9ef087&revision=2&sha256=2dd2a4f68608575a3891ac79d19faf115aa0b26111e21070168d9285cbd97434) and jzlu’s
[reference implementation](https://crucible.fail/#notebook?note=6e79f9a7-9669-48da-b1f5-4a5ddb1e8a09&revision=2&sha256=22de8df9f0d6c838977860926f18326215234bd5aba119bfff611fdfd5434f90) and
[parameter analysis](https://crucible.fail/#notebook?note=49606b55-8b8b-4b2f-9cdf-cb6856c8869f&revision=4&sha256=e5851e14ae51682ddc585da6e9535d97763e7da1c80277f2800ce11196395553). The C implementation retries only
the action that exhausted its draw limit. The retry uses the original inputs
and fresh randomness. An inconclusive validation is a resource failure.

[Agreement and bounded sampling](CORRECTNESS.md) gives the assumptions and
finite sampling bound. That bound concerns honest completion. It says nothing
about the cost of recovering a key. This profile models passive recovery with
no decapsulation oracle. The variable-time adapter is for isolated research
instances only. Keep it away from production secrets.

## Reproduce the checks

Install a C11 compiler, OpenSSL 3 development files and pkg-config. From the
repository root, run

```sh
python3 -m crucible_schemes show csidh-kem
python3 -m crucible_schemes costs csidh-kem --configuration csidh-n11
python3 -m unittest discover -s tests -p test_csidh.py
```

The tests build the same adapter selected by the catalogue. A test-only
random stream lets them compare the public key, private key, ciphertext and
shared secret to a separate full-point calculation at all 64 levels.
The tests also force failures in decoding, randomness and bounded sampling.
On Linux they exercise the extreme fields and largest isogeny under AddressSanitizer
and UndefinedBehaviorSanitizer.

To regenerate the synthetic fixtures, use SageMath with PARI. The oracle
works in reverse prime order with full points and Vélu quotients. It also
regenerates the fields and checks agreement in both directions.

```sh
sage -python tests/fixtures/csidh/full_points.py /tmp/csidh-vectors.json
cmp /tmp/csidh-vectors.json tests/fixtures/csidh/vectors.json
```

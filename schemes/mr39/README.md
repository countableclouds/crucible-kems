# MinRank shared-support KEM (MR39)

Release `mr39-ladder-v1` implements the ten seeded profiles in Crucible notebook revision 4. The construction and wire formats are in the [specification](constructions/mr39-ladder-v1/specification.txt). Each configuration selects a binary matrix side length. See [why MR39 decodes](CORRECTNESS.md) for the rank bound, message length and sampling limits. Concrete hardness is unestimated.

```sh
python3 -m crucible_schemes show mr39
python3 -m crucible_schemes costs mr39 --configuration mr39-m9
python3 -m unittest discover -s tests -p test_mr39.py
```

The adapter uses OpenSSL 3 libcrypto for fresh random bytes and SHAKE256. The conformance test uses a C compiler and `pkg-config libcrypto`. It supplies deterministic coins only in the test binary. Across 40 exchanges it hashes the public key, private key, ciphertext and shared secret in the published order and checks revision 4's transcript digest.

An exhausted basis sampler stops the operation with the runner's `CE_ERROR` status and zero output lengths. Malformed records and decoder failures return `CE_REJECT`. The implementation uses variable-time arithmetic.

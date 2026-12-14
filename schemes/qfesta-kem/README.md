# QFESTA Split

Alice publishes an elliptic curve with two marked points. Bob hides the same
number in the marks on two new curves. Alice uses a point she kept private
to combine the curves and read the number. They hash it with the exchange
to get a 49-byte key.

The proposed challenge gives one fresh public key and one ciphertext.
Recover that shared key. The fixed setup, code and byte format are public.
There is no server interaction with the private key after the exchange.

| Level | Scale | Prime bits | Message bits | Public key | Ciphertext |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 44 | 34 | 35 | 62 |
| 8 | 17 | 63 | 55 | 48 | 88 |
| 16 | 32 | 108 | 100 | 75 | 142 |
| 24 | 64 | 206 | 196 | 135 | 262 |
| 32 | 128 | 398 | 388 | 255 | 502 |

The table counts transmitted bytes, including both eight-byte headers.
The public setup is stored once per configuration. See
[the specification](constructions/qfesta-split-v1/specification.txt),
[parameter selection](DISTRIBUTION.md) and
[the conditional agreement argument](CORRECTNESS.md). The supporting
derivations trace [binary quotients and signs](QUOTIENT.md) and
[ternary walks and encoding](WALK.md). The [independent checks](../../tests/fixtures/qfesta/README.md)
include a replay of the norm searches using public integer witnesses.
A [separate rate check](RATE-CHECK.md) lets a reviewer draw fresh
randomness and verify a compact answer across all 64 searches.

## What belongs to this version

[Nakagawa and Onuki](https://opencryptology.org/2023/1468/versions/20260428T172000Z.pdf#page=24)
supply the mathematical construction.
[jzlu’s proposal](https://crucible.fail/#notebook?note=cb419553-1da8-45ee-b469-0c416f90acdb&revision=3&sha256=84d78d473947f812eafbb15af85188409a48f61de753901bad72dd024c041474)
and [countableclouds’ implementation](https://crucible.fail/#notebook?note=070dcc3d-047a-4ac0-ad59-49339f267a76&revision=10&sha256=a13e049e25db0c410a044281b309c2e24f3e1750a9ac49183b474b7df06edc02)
motivate this work. Level 32 uses their QFESTA-128 arithmetic and retains
the exact public setup from revision 10. The original proposal and its
bounty concern a different profile.

This research variant fixes all 32 public setups, a bounded norm law,
coin tapes, signed encodings and a KEM transform. It handles an early
split by continuing from the resulting pair of curves. The
[native adapter](../../implementations/qfesta_adapter.c) has no Sage
runtime dependency. The arithmetic uses variable time. Use disposable,
isolated exchanges only.

**Status** · Proposed for independent review. The final scale is not a
128-bit security claim. No recovery costs have been calibrated. The
[website mapping](constructions/qfesta-split-v1/website-binding.json)
is included in the proposed publication registry. The scheduled measurement
run can use it after review and acceptance on the main branch. No family,
bounty or first-solve credit is requested.

## Reproduce

Run from the repository root with Python 3.11 or newer, a C11 compiler
supporting 128-bit integer intermediates, pkg-config and OpenSSL 3.

~~~sh
python3 -B -m crucible_schemes validate
python3 -B -m unittest discover -s tests -p test_qfesta.py
Q=schemes/qfesta-kem/constructions/qfesta-split-v1
python3 -B "$Q/setup/compile_tables.py"
python3 -B "$Q/setup/check_lower_bounds.py"
python3 -B "$Q/calibration/replay.py"
~~~

The last two commands perform the full integer check and sampler replay.
For a short check, use `python3 -B "$Q/calibration/replay.py" --summary`.
The [independent checks](../../tests/fixtures/qfesta/README.md)
include Sage setup verification, the separate transcript computation
and an elliptic-map oracle for product chains. The synthetic vectors
are deterministic. No public solve or participant key is involved.

For a fresh Linux measurement use the repository’s pinned OpenSSL
archive, Valgrind, and an unused output directory. The standard
collector uses five timing workers per setting and independent memory
observations. A local run does not authorize official publication.

~~~sh
python3 -B scripts/build_openssl.py --archive "$OPENSSL_ARCHIVE" --output "$BUILD"
python3 -B -m crucible_schemes evaluate qfesta-kem --release qfesta-split-v1 \
  --implementation native-v1 --dependency "$BUILD/artifact.json" \
  --memory full --output "$RUN"
python3 -B -m crucible_schemes report-evaluation "$RUN" --output "$AUDIT"
~~~

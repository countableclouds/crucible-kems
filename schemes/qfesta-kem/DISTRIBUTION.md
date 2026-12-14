# Choosing the 32 settings

The route has four bands of eight levels. At small sizes the route
preserves unit changes. Later it uses coarser increments to reach the
published arithmetic endpoint in a reasonable number of steps.

| Levels | Scales | Step | Added binary steps per increment |
| --- | --- | ---: | ---: |
| 1–8 | 10–17 | 1 | 3 |
| 9–16 | 18–32 | 2 | 6 |
| 17–24 | 36–64 | 4 | 12 |
| 25–32 | 72–128 | 8 | 24 |

The key design choice is to vary a single scale and derive the full
arithmetic from it. The binary exponent is $3(t+2)$. The ternary
length is $3\lceil t/\log_2 3\rceil$. Each scale fixes the first
eligible cofactor yielding a prime. No setting is chosen by seeing
which individual challenge instances happen to be easy.

## Why not start below 10?

At scale 5, $d(N-d)<p$, outside the declared setup constraints.
At scale 9, all 109 signed coordinate pairs fail the first representation
routine. The [integer check](constructions/qfesta-split-v1/setup/check_lower_bounds.py)
reproduces the latter obstruction. The proposed start is the first
integer following that gap. This choice leaves small exploratory cases
outside the supported list. It makes no claim of optimal spacing.

The first level has a 34-bit message. The last has a 388-bit message
and a 398-bit field prime. Those are sizes. Neither is a work factor.
There is no assertion that the steps are equal in difficulty, or that
actual difficulty increases monotonically. An empirical recovery study
would be needed to judge the spacing. Any change of the finite laws or
settings needs a separately identified version.

## Public data and randomness

The [setup](constructions/qfesta-split-v1/setup/settings.json) is fixed.
For each smaller setting the generator enumerates candidate points using
a domain-separated SHAKE stream, projects to full binary order, checks a
primitive pairing and keeps the first admissible ordered basis. It evaluates
the half-integral actions using genuine lifts over the quartic extension.
The Smith-form computation uses the whole modular kernel lattice. These
choices are reproducible and carry no entropy credit. The final row
checks the [earlier public anchor](constructions/qfesta-split-v1/setup/anchor.json)
byte-for-byte as an input, then verifies its actual mathematics.

Key generation draws 64 independent fresh bytes. The sender draws a
uniform integer in $[0,N/4)$ with fresh randomness. The canonical
basis on each transmitted curve depends on its coefficient and the
fixed row. The two norm searches sample signed disk coordinates in a
fixed order. This law is not uniform over the disk or the represented
quaternions. The second coordinate's range depends on the first.
The first acceptable trial wins. The recipient reproduces the exact
encryption before returning the key. No new instance is substituted
after a failed exchange.

## Claims to check

1. Does the product arithmetic implement the specified maps for every
   honest pair of curves, including the last two steps and early splits?
2. Do the remaining 33 norm distributions satisfy the proposed per-trial
   lower bound? The original 28 certificates and [three more counts](../../tests/fixtures/qfesta/README.md#supplemental-integer-certificates)
   cover key generation through Level 20 and encryption through Level 11.
   The [exact trial law](NORM-RATE.md) gives one route to an integer proof.
3. What recovery effort is actually observed at each setting? Separate
   that question from honest exchange speed and recorded process memory.

See the [agreement argument](CORRECTNESS.md) for the assumptions and
[the byte specification](constructions/qfesta-split-v1/specification.txt)
for the exact challenge law.

# QFESTA independent checks

Run from the schemes repository root. Only synthetic vectors and public
parameters enter these commands. The deterministic fixture values are
public and unsuitable for generating real instances. Keep assertions
enabled. The ordinary source checks need OpenSSL 3, pkg-config and a C11
compiler. The independent arithmetic checks use SageMath 10.1.

~~~sh
Q=schemes/qfesta-kem/constructions/qfesta-split-v1
F=tests/fixtures/qfesta
T=$(mktemp -d)
cc -O3 -std=c11 -Ievaluation/kemkit "$F/kat_driver.c" $(pkg-config --cflags --libs libcrypto) -o "$T/kat"
python3 -B "$F/kat.py" "$T/kat" >"$T/synthetic.json"
cc -O3 -std=c11 -Ievaluation/kemkit "$F/series.c" $(pkg-config --cflags --libs libcrypto) -o "$T/series"
"$T/series"
sage -python "$Q/setup/check_setup.py"
cc -O3 -std=c11 -Iimplementations "$F/product_driver.c" $(pkg-config --cflags --libs libcrypto) -o "$T/product"
sage -python "$F/product_oracle.py" "$T/product"
~~~

The [known-answer hashes](kat-sha256.json) bind the seed, message, both
serialized keys, ciphertext, shared key and fallback for a one-byte-short
ciphertext. The [separate series](series.c) performs 12 more complete
exchanges at each scale. The [ordinary interface](conformance.c) checks
the exact capacities and stable behavior at both endpoints.

The [elliptic oracle](product_oracle.py) builds its own maps in Sage and
compares their marked images with product chains evaluated by the native
code. It exercises degree-three and degree-seven components, changes of
coordinates and repeated returns to a product. The original 222 cases
include 1,158 interior returns, 4,522 redirected doublings and 51
compatible lifting steps.

The next 162 comparisons select marks that require the alternate
translation during gluing. Five short chains each exercise all 32 pairs
of halves with the prescribed doubles. Two additional examples check the
two orientations at the full 390-step length. The combined 384 map
comparisons exercised the alternate translation 582 times in SageMath
10.1. The [coordinate argument](../../../schemes/qfesta-kem/GLUING.md)
explains the selection rule and the hypotheses under which the singleton
case cannot arise. That fallback was never observed.

Nine additional tests exercise the direct graph quotient on isomorphic
factors. They include both exceptional automorphism groups, a curve with
only sign symmetry, and a 390-step sequence interleaving two isomorphic
factors. These tests check 452 graph steps against explicit group maps
and their duals. The combined 393 comparisons require one matching of the
factors and one isomorphism per factor carrying both marks.

The separate 384-exchange series exercises 434 direct graph transitions.
Neither suite exhausts the possible inputs.

## Separate transcript computation

For this additional check prepare the exact
[public revision 10](https://crucible.fail/#notebook?note=070dcc3d-047a-4ac0-ad59-49339f267a76&revision=10&sha256=a13e049e25db0c410a044281b309c2e24f3e1750a9ac49183b474b7df06edc02)
using its `PUBLIC-REPRODUCE.txt`, the
[upstream revision](https://github.com/hiroshi-onuki/QFESTA-SageMath/tree/18f56d1d4eb4e05f6eddba66cdeadfd656a06981) and PyCryptodome 3.23.0.
Use the Crucible CLI with public note access if the site requires a
participant connection. No unpublished files are needed. Review the
available sources before executing them in an isolated research process.
Set `R10_DIR` to the prepared directory containing `fixed_setup.py`,
`upstream`, `corrected` and `deps`. The checker verifies the 32 published
files and 39 arithmetic source files against [these hashes](inputs.json)
before importing the reference arithmetic.

~~~sh
sage -python "$F/check_transcripts.py" "$R10_DIR" "$Q/setup/settings.json" "$T/synthetic.json"
~~~

The local [Sage product implementation](split_reference.py) adapts the
published project’s theta routines to continue through products.
[The transcript checker](check_transcripts.py) independently derives
the coins, norm coordinates, encodings, pairings and key bytes. For the
walks it compares the radical arithmetic with explicit elliptic isogenies.
It uses the known synthetic message to check the recipient’s projected
point. Across the 32 vectors it checks 96 product quotients and 2,898
ternary steps. These computations provide cross-implementation evidence.
They share the mathematical model and do not constitute an independent
human review, a proof of every chart, or an estimate of recovery cost.

## Exact small probabilities

The [rate calculation](../../../schemes/qfesta-kem/NORM-RATE.md) and
[counting program](count_rates.py) exclude an unorientable square for
all 64 searches. They compute the entire signed disk for the 13 searches
with height at most one million, including both coordinate orders.
The [exact fractions](small-rates.json) include the number of representatives
with zero, one or two successful choices of the first swap. The optional
C check replays both swaps even for rejected pairs.

~~~sh
F=tests/fixtures/qfesta
python3 -B "$F/count_rates.py"
T=$(mktemp -d)
cc -O3 -std=c11 -Iimplementations "$F/norm_driver.c" $(pkg-config --cflags --libs libcrypto) -o "$T/norm"
python3 -B "$F/count_rates.py" --driver "$T/norm"
~~~

## Comparison with the published sampler

With the public revision 10 directory from the separate transcript check,
run the following optional SageMath comparison. The script reads the saved
Split example, checks the fingerprint of the original sampler before import
and tests both swaps on each of the 320 reported endpoint pairs. Compare
the result to [the saved counts](endpoint-replay.json). Only the two
largest-setting rows have this correspondence. The
[trial derivation](../../../schemes/qfesta-kem/NORM-RATE.md) states the
common sufficient condition and the difference in the residual tests.

~~~sh
F=tests/fixtures/qfesta
sage -python "$F/replay_endpoint.py" "$R10_DIR" "$F/rate-challenge.json" "$F/rate-response.json"
~~~

## A fresh verifier check

[The rate check](../../../schemes/qfesta-kem/RATE-CHECK.md) describes a
finite public-coin test, its soundness proof, the saved example and the
separate native replay. A reviewer draws the vector. The answerer may see
it and must return 160 distinct successful indices for each row.
Use the saved example to check reproducibility. A new review needs a
fresh draw after fixing the inputs.

## Checking the lower bound with independent disk samples

The [integer witness check](check_witnesses.py) uses the same sufficient
predicate as the deterministic certificates. It imports no native sampler
and never reads the earlier C survey counts. A separate audit stream draws
a signed first coordinate uniformly and a signed second coordinate
uniformly conditional on the first, using byte rejection. Sampling points
uniformly from the disk would give the wrong weights.

The plan fixed the 32 scales, two degrees, **65,536 pairs per case** and
a threshold of **96 qualifying pairs** before the first sample. The run wrote its input hashes and a single fresh
64-byte public sample identifier before processing any row. Its
[receipt](norm-witnesses.json) permits replay. This is a local ordering of
events with no external timestamp or independent source of randomness.

For each pair the predicate checks the factor tests and the existence of
an orientation choice. If it succeeds, at least half of all orientations
pass. Even remainders require both coordinates to have the same prescribed
parity. When the remainder is odd, swapping one odd factor interchanges the
two parities for any fixed choices on the other factors. The norm is
unchanged. See [the parity argument](../../../schemes/qfesta-kem/CORRECTNESS.md#5-sampling-and-finite-caps).

Let $p$ denote the probability that one trial succeeds with ideal uniform
interval draws, before applying the finite rejection caps. The separate cap
allowance in §5 covers integer draws that run out of attempts. Conditioning
on completion of both bounded draws could reweight the first coordinate,
since the second interval depends on it. Let $q$ denote the probability
of a qualifying pair with those same ideal interval draws. We have $q\le2p$. If $p\le2^{-14}$ then the expected witness count
is at most eight. Under independent uniform draws, the probability of
observing at least 96 is at most $e^{88}/12^{96}$ by the multiplicative
Chernoff bound. A union bound over 64 cases is below $2^{-211}$, checked
using the rational inequality $e<2719/1000$. This is a bound on the
chance that this test passes a low-rate row in that model. It does not
assign a probability to any fixed sampler's being correct. It cannot
replace the 34 outstanding deterministic bounds.

All 64 cases passed. Of 4,194,304 pairs, 162,812 qualified. The smallest
count was 488 at scale 128 for the encryption degree. The
[separate C replay](norm_driver.c) passes those public pairs to the real
single-trial routine. Each pair gets two calls differing only in the first
swap bit. The [checker](replay_witnesses.py) verifies exactly one acceptance
for each odd remainder and two for each even remainder. It centers every
returned coefficient modulo $N$, checks the original disk coordinates and
reconstructs the **integer** norm equation. Of 325,624 calls, 196,258
returned an integral solution and the other 129,366 took the expected
parity rejection. This conditional replay checks the implementation.
It does not supply a second independent probability estimate.

~~~sh
F=tests/fixtures/qfesta
python3 -B "$F/check_witnesses.py" --summary
python3 -B "$F/check_witnesses.py" --jobs 2
cc -O3 -std=c11 -Iimplementations "$F/norm_driver.c" $(pkg-config --cflags --libs libcrypto) -o "$T/norm"
python3 -B "$F/replay_witnesses.py" "$T/norm" --jobs 2
sage -python "$F/check_identities.py"
~~~

The Sage calculation uses exact polynomial identities for the ternary
quotient, two-isogeny, doubling, halving, coordinate changes and final
phases. It also checks the signed four-torsion completion modulo four.
The [quotient](../../../schemes/qfesta-kem/QUOTIENT.md) and
[ternary walk](../../../schemes/qfesta-kem/WALK.md) arguments give the
geometric hypotheses for the identities.

## Supplemental integer certificates

The original [integer checker](../../../schemes/qfesta-kem/constructions/qfesta-split-v1/setup/check_lower_bounds.py)
and its table cover 28 cases. The [two further certificates](disk-bounds.json)
extend the first search through Level 19 and the second through Level 11.
They cover the first degree at scale 44 and the second at scale 22. The
native sampler, public settings and original certificate table are unchanged.

The [generator](certify_disk.cpp) visits a subset of the disk in rows with
decreasing positive $z$, starting at the integer radius. It restricts the
second coordinate to $0\le w\le z$. Every omitted point contributes zero
to the bound. A sieve makes this practical. The [verifier](verify_disk.py)
runs the original exact predicate on each listed point and uses no sieve.
The integer data consists of canonical unsigned LEB128 values. The first
value in a row is $w+1$. Subsequent positive values are gaps between
strictly increasing $w$ coordinates. A zero ends the row, including an
empty one. Positive $z$ and these ordering rules exclude duplicate points.

The verifier counts all sign choices once and charges the swapped pair
separately when $w\ne z$. An even remainder forces the required parity in
both coordinates, so the contribution includes all orientations. An odd
remainder contributes half. Each contribution is rounded down in units
of $2^{-64}$. The two files exceed $2^{50}$ units by 42,283,565 and
11,761,770 respectively for the first and second searches. This is
enough to establish the $2^{-14}$ floor for those trials under ideal
draws. The [agreement argument](../../../schemes/qfesta-kem/CORRECTNESS.md)
states the other conditions.

The full calculation is opt-in. The ordinary tests check small examples
including both parities, the two orders, a zero coordinate and malformed
encodings. To reproduce the large cases, run in the repository root with
Python 3.11 or later, GMP and a C++17 compiler on a 64-bit target.

~~~sh
F=tests/fixtures/qfesta
SETUP=schemes/qfesta-kem/constructions/qfesta-split-v1/setup
T=$(mktemp -d)
c++ -O3 -std=c++17 "$F/certify_disk.cpp" $(pkg-config --cflags --libs gmpxx) -o "$T/certify"
python3 -B "$F/check_disk_certificates.py" "$SETUP" --generator "$T/certify" --jobs 2
~~~

The generator runs once for each case and uses a temporary file. With
existing witness files, replace `--generator "$T/certify"` with
`--directory path/to/files`. The binary files stay outside the repository.

### Level 20 key generation

The [next count](extended-bounds.json) covers 63,547,127 pairs at scale
48, corresponding to 508,376,008 ordered signed pairs. The same
integer verifier checks the representation and the weight of every
pair. The result exceeds the target by 18,538,619 units. With the
directories and compiler output from the commands above, run the
following to regenerate the file and compare the full receipt.

~~~sh
python3 -B - "$T" "$F" "$SETUP" <<'PY'
import json, pathlib, subprocess, sys
tmp, fixtures, setup = map(pathlib.Path, sys.argv[1:])
data = json.loads((fixtures/"extended-bounds.json").read_bytes())
row, = (d for d in json.loads((setup/"settings.json").read_bytes()) if d["scale"] == 48)
points = tmp/"disk-48-d.bin"
with points.open("xb") as fp:
    subprocess.run([tmp/"certify", row["p"], str(row["a"]), row["D1"], "3000000000"],
                   stdout=fp, check=True)
output = subprocess.check_output([sys.executable, "-B", fixtures/"verify_disk.py",
                                  setup, "48", "d", points, "--jobs", "2"])
assert json.loads(output) == data["certificates"][0]
PY
~~~

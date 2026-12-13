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
coordinates and repeated returns to a product. Both full-length examples
have 390 binary steps. The 222 cases include 1,158 interior returns,
4,522 redirected doublings and 51 compatible lifting steps. The separate
384-exchange series exercises 434 direct graph transitions. The tests
do not cover every projective chart. In particular the product cases
did not hit the singleton or alternate-translation branches during gluing.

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

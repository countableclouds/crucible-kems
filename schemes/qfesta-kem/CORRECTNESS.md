# Why the two keys agree

Consider a **single honest exchange** at one of the 32 settings in
[the specification](constructions/qfesta-split-v1/specification.txt).
Failure includes a refused draw, exhausted sampler, unavailable algorithmic
chart, invalid honest encoding, fallback on an honest ciphertext or unequal
keys. Starting over does not erase a failure. We assume exact public data and
arithmetic. Process, memory, entropy-service and deadline failures are
additional operational events, which must be recorded separately.

**Claim status.** The target is less than $2^{-128}$ at each setting, conditional
on the arithmetic implementation premises in §4, ideal independent tapes and
the one-trial lower bounds in §5. The algebra below explains why a correctly
computed quotient works. The [quotient derivation](QUOTIENT.md) and
[walk derivation](WALK.md) trace the remaining maps. They are proposed
arguments for review under the stated hypotheses. This document gives no work factor for
recovering a key.

## 1. Fixed data

Write $N=2^e$, $x=2^{t+2}$ and $y=3^b$. The two odd degrees are
$d=x-y$ and $D=x^2+xy+y^2$. The two walks together have degree $T=y^3$.
The identity $dD+T=N$ follows from a difference of cubes.

The [Sage check](constructions/qfesta-split-v1/setup/check_setup.py) verifies
the prime search, basis, pairing, integral actions and selection rule. Since
$p+1=3fN$ with $\gcd(f,6)=1$, the starting curve with $j=1728$ has Frobenius
$[-p]$ over the quadratic field. This remains true on rational isogenous curves.
The group of rational points on each such elliptic factor is
$(\mathbb Z/(p+1))^2$. In particular three divides $p^2-1$ exactly once.
The prescribed inverse of three modulo $(p^2-1)/3$ exists. The radical walk
checks each root against its cube.

In the indicated order, the coordinates $(a,b',z,w)$ mean
$a+b'i+z(i+j)/2+w(1+ij)/2$, with $j$ the $p$-power Frobenius on the
starting curve. Four times the norm is
$(2a+w)^2+(2b'+z)^2+p(z^2+w^2)$. Thus an accepted output for degree $r$
has norm $r(N-r)$ exactly. This uses the final square and parity checks,
irrespective of whether a leftover integer is prime.

## 2. Why a norm gives the requested degree

Let $E=E_0$ and let $\gamma$ be the selected endomorphism. Write a hat
for the dual. The first product map $\Phi:E^2\to A$ has kernel
$K=\{((N-r)P,\gamma P):P\in E[N]\}$. It has order $N^2$ and is isotropic
because $(N-r)^2+\deg\gamma=N(N-r)$. For the induced principal polarization
$\widehat\Phi\Phi=[N]$.

Consider the self-adjoint endomorphism

$$
B=\begin{pmatrix}r&-\widehat\gamma\\-\gamma&N-r\end{pmatrix}.
$$

It satisfies $B^2=NB$. The image of $E[N]^2$ under $B$ lies in $K$.
For the first column this follows from $r=-(N-r)$ modulo $N$. For the
second use the inverse of $N-r$ modulo $N$ and
$\gamma\widehat\gamma=[r(N-r)]$. Hence $\Phi B$ factors through $[N]$,
say $\Phi B=U[N]$. Moreover $B$ kills the full elliptic image of the
column $(N-r,\gamma)$, so $U$ also kills that image by surjectivity
of multiplication by $N$ there. In particular $U$ kills $K$ and descends
to $\Pi:A\to A$ with $\Pi\Phi=U$.

Then $\widehat\Phi\Pi\Phi=B$. The relations for $B$ show that $\Pi$ is
a nontrivial integral, self-adjoint idempotent. Its image and the image
of $1-\Pi$ give an orthogonal product of elliptic curves. Restrict the
first projection of $\Phi$ to the two inputs. Its degrees are the diagonal
entries $r$ and $N-r$ of $B$. On marks from the first input, the two output
pairings therefore have exponents $r$ and $N-r$. These differ modulo
$N$ since $r$ is odd and $N>2$. The test selects degree $r$ even if the
two output curves are isomorphic. This applies to both $r=d$ and $r=D$.

## 3. Why the recipient sees the sender's point

Write $\mu:E_0\to E_m$ for Alice's degree-$d$ restriction and $\nu$ for
Bob's degree-$D$ restriction. Write $\rho$ for the walk of degree $T$
from $E_m$ through Alice's public curve to Bob's right-hand curve.
Let $P_m=\mu(P)$. Removing Alice's mask leaves first marks
$X=[\beta]\nu(P)$ and $W=[\beta]\rho(P_m)$, up to one common sign per
pair of marks. The second marks use $Q$ and $\beta^{-1}$.

The pairing on the two generators of the new kernel is trivial since
$d^2 D+dT=dN$. The first projection is a basis, so the kernel again has
order $N^2$. For the corresponding polarized quotient $\Psi$, consider
the row $R=(\mu\widehat\nu,\widehat\rho)$, with signs chosen according to
the two input pairs. On $([d]X,W)$ it gives $[\beta(dD+T)]P_m=0$,
and it vanishes on the other generator too. Thus $R=S\Psi$.
Now $R\widehat R=[dD+T]=[N]$ and $\Psi\widehat\Psi=[N]$ imply
$S\widehat S=1$. This splits off $E_m$ as a principally polarized
elliptic factor. The two restrictions to the right input have degrees
$T,N-T$. The pairing with exponent $dT^2$ identifies the correct one.

Only a sign ambiguity remains on $E_m$. If it had $j=1728$, both $d$
and $N-d$ would be norms of endomorphisms of $E_0$ by §2. One is
$3\bmod4$. Any endomorphism of norm below $p/4$ is Gaussian by the
norm formula, so that is impossible. If it had $j=0$, an automorphism
$\omega$ of order three would give $\widehat\mu\omega\mu$ of norm
$d^2<p/4$ and trace $-d$ by cyclicity. A Gaussian integer has even
trace. The row checks include $4\max(N,d^2)<p$.

The image of $(0,W)$ on the selected factor is therefore
$\pm[T\beta]P_m$. Here $P_m$ has exact order $N$ and $T$ is odd.
After dividing the unique coefficient by $T$ modulo $N$, the smaller
of the two signs gives $\beta$ because $1\le 2m+1<N/2$. Deterministic
re-encryption sees the same tape, marks, normalizations and bytes, and
the two key derivations coincide.

## 4. Where implementation review matters

The algebra determines the terminal polarized surface. It does not require
either product chain to avoid intermediate products. The computational
premise is that the concrete routines faithfully realize all these maps
on the support of the finite algorithm. In particular a reviewer should
check the following points.

* **Ordinary and exceptional products.** A maximal isotropic subgroup of
  two-torsion has projections of ranks $(1,1)$ or $(2,2)$. The first case
  gives two degree-two maps. A full-rank graph induced by an isomorphism
  $h$ gives $(P-hQ,P+hQ)$, whose adjoint composite is $[2]$. A remaining
  graph uses a gluing map. The generators, both marks and their relative
  signs must describe the same quotient when the exponent decreases.
* **Theta charts.** The change of basis, the compatible order-eight lifts
  when only order four remains, the denominators and the last two choices
  of roots must be valid for every reachable input. A missing coordinate
  in a gluing image is recovered with a common nonzero component after
  translation. When a doubling coordinate vanishes, the code doubles
  on the source and transports through the prefix, using
  $\phi([2]P)=[2]\phi(P)$. This removes that chart dependency.
* **Splitting and signs.** Test the ten even constants at each step.
  In a product chart a nonzero rank-one matrix has a nonzero row and
  column. Their projective classes recover both lines. Given a pivot $U$
  with $2U\ne0$, a sign choice for a second non-fixed point $V$ is
  determined by $x(U+V)$. Equality with $x(U-V)$ would force either
  $2U=0$ or $2V=0$. A factor with only fixed marks needs no sign.
* **Walk and bytes.** The three-isogeny formulas must carry all marks
  including their sum to the stated normalized curve. Each pair has a
  primitive pairing, hence odd determinant. The first column has a unit,
  which determines the omitted coefficient. Multiplying the first mark
  by an odd scalar preserves its order-four x-coordinate. Identical
  deterministic encryption must produce identical signed encodings.

The [binary chain argument](QUOTIENT.md) checks the order-eight lifts,
the symplectic basis, the chart changes, coherent relative signs and
selection by the Weil pairing. Its induction restarts at each product.
The [ternary and encoding argument](WALK.md) gives the field-of-definition
calculation for the radical steps and the signed point round trip.

The [product oracle](../../tests/fixtures/qfesta/product_oracle.py) compares
the C maps with separately constructed elliptic maps, including early splits.
The [gluing coordinate argument](GLUING.md) treats the missing component
and the two choices of pivot under explicit local hypotheses.
The [transcript oracle](../../tests/fixtures/qfesta/check_transcripts.py)
checks complete synthetic exchanges against separate Sage arithmetic.
These checks cover examples of honest paths. An unhandled reachable case violates
the premise. It cannot be accounted for by resetting the exchange.

## 5. Sampling and finite caps

Model the SHAKE tapes as independent random blocks for distinct framed
inputs. Repeated inputs replay exactly. First analyze draws from the
intended uniform intervals, then separately charge any failure of a
bounded integer draw.

**One-trial success rate.** Key generation and encryption each search
for a representation of an integer as a norm. One try samples two
coordinates and tests whether it can complete the other two. The
two searches use different degrees, so 32 levels give 64 rates.

**Sampling assumption.** At each of Levels 21–32 for key generation
and Levels 12–32 for encryption, a single try succeeds with probability
at least $2^{-14}$ (one in 16,384). The bound applies separately to
each of these 33 searches, with the exact interval distribution, first
100 small primes, residual test, signs and parity. The counts below
establish the same bound for the other 31 searches.

Each search stops at the first success or after $2^{21}$ tries.
Under independent ideal draws, exhausting the limit requires every
try to fail. Its probability is at most $(1-2^{-14})^{2^{21}}\le e^{-128}$.
This calculation concerns an honest exchange. It gives no estimate of
the work needed to recover the key.

The [integer check](constructions/qfesta-split-v1/setup/check_lower_bounds.py)
certifies this premise for both degrees at levels 1–10 and for $d$ through
level 18. The [certificate](constructions/qfesta-split-v1/setup/lower-bounds.json)
can be regenerated with no native library. For $H=\lfloor4r(N-r)/p\rfloor$,
the ordered point $(z,w)$ has mass

$$
\frac{1}{(2\lfloor\sqrt H\rfloor+1)(2\lfloor\sqrt{H-z^2}\rfloor+1)}.
$$

A witness requires success of each deterministic factor test and at least
one randomized orientation. A product of Gaussian integers preserves the
required norm. When the remainder is even, its residue modulo four forces
the required parity of both coordinates. When it is odd, swapping the
components of one odd factor exchanges which component of the product
is odd. The orientation bit is fair. Thus at least half of the draws for
each witness succeed. Count signs once and weight the two orders
separately. The checker rounds each contribution down in units of $2^{-64}$
and stops once it reaches $2^{50}$ such units. Unvisited points contribute
zero to this lower bound.

For comparison, at $t=9$ the first degree has $H=35$. There are 109 signed
pairs and 18 distinct remainders. None passes the specified factor test.
The checker also excludes a residual-free square that needs no random
orientation. This obstruction concerns this finite sampler. It makes no
claim that these numbers admit no representations under a different law.

Two [supplemental certificates](../../tests/fixtures/qfesta/README.md#supplemental-integer-certificates)
extend this result through level 19 for $d$ and through level 11 for $D$.
They check 11,869,159 pairs at scale 44 and 48,381,161 pairs at scale 22
respectively. They use the same integer predicate, counting all orientations
for even remainders.

A [larger count](../../tests/fixtures/qfesta/extended-bounds.json) verifies
63,547,127 pairs for key generation at Level 20. This brings the total
to 31 of 64 searches.

[Nakagawa and Onuki,
§2.3, Algorithm 1](https://opencryptology.org/2023/1468/versions/20260428T172000Z.pdf#page=7)
discuss the fraction of norm representations their search might reach.
That fraction alone gives no bound on the probability mass of successful
draws for this disk distribution and finite predicate.
The [fixed-count experiment](constructions/qfesta-split-v1/calibration/README.md)
measures ordinary frequencies. It cannot resolve failure probabilities of
order $2^{-128}$.

A [separate integer sampling check](../../tests/fixtures/qfesta/README.md#checking-the-lower-bound-with-independent-disk-samples)
tests the same 64 cases using a sufficient condition on disk coordinates.
The smallest count was 488 witnesses in 65,536 pairs. The preselected
threshold was 96. The test also replayed all 162,812 qualifying pairs
through the native sampler with two choices of orientation. The results
matched the parity prediction and every returned solution satisfied the
integer norm equation. Under independent ideal draws, the probability
of even one case with success below the floor passing this preselected
test is below $2^{-211}$. This controls a sampling test's error rate.
It does not turn any of the other 33 cases into deterministic bounds.

The [exact rate calculation](NORM-RATE.md) rules out a square with no
orientation at every setting. It proves the parity weights and reduces
the remaining problem to an explicit sum. A complete enumeration
checks 13 small cases, all within the already certified set.

A [short public-coin check](RATE-CHECK.md) lets a reviewer fix the
inputs and draw fresh randomness, then verify 160 successful indices
per row. The chance that any row at or below the required rate can pass
is below $2^{-566}$, even for an answer chosen after seeing the draw.
The saved example proves every search has some successful inputs.
Its replay alone cannot prove the full rate floor.

**Point slots.** A uniform x-coordinate with one sign bit gives $2p^2$
slots. Each finite point has exactly one slot, including points of order
two. Under multiplication by the odd cofactor, a fraction $3/4$ of group
elements give a full-order binary point and a fraction $1/2$ give such
a point independent of an already fixed first point. Under multiplication
by $fN$, a fraction $8/9$ give a nonzero ternary point. None of these
successes uses infinity. The smallest success probability per slot is
$(p+1)^2/(4p^2)>1/4$. There are two initial ternary points and at most
six canonical basis members for the three public records. Re-encoding or
re-reading a record reuses its basis. At 1,024 slots per point, the
corresponding term is at most $8(3/4)^{1024}$.

**Integers.** Each call to Below uses its minimal bit width. Rejection
probability per attempt is below $1/2$ unless the interval is exact, in
which case it is zero. One call therefore fails with probability at most
$2^{-256}$. There are at most $4\cdot2^{21}+16\cdot1024+3\cdot81<2^{25}$
distinct calls in the honest experiment. Fixed-width bits need no rejection.

Adding the bounds gives

$$
2e^{-128}+8(3/4)^{1024}+2^{25-256}<2^{-128}.
$$

An exact rational upper bound using $e_{\rm Euler}>8/3$ is checked in
[the tests](../../tests/test_qfesta.py). The two exponents here refer to a
probability target and the mean number of successes at the trial lower
bound. Neither is a security estimate.

## References and scope

* [Nakagawa and Onuki, QFESTA, Algorithms 2–6 and parameter tables](https://opencryptology.org/2023/1468/versions/20260428T172000Z.pdf#page=24)
* [Dartois, Maino, Pope and Robert, §§3–4 and Appendix A](https://opencryptology.org/2023/1747/versions/20260428T172000Z.pdf#page=29)
* [Proposal and implementation credits](README.md)

The original papers describe the underlying constructions. The finite
sampler, wire format, domain framing and product-aware implementation
here require review as a separate research proposal.

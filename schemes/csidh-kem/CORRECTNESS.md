# Agreement and bounded sampling

The following argument applies to an honest exchange on a registered field.
It assumes the CSIDH action, correct arithmetic and independent uniform random
bytes. Hardware faults, RNG failures, allocation failures and outside time
limits are outside this probability model. The test suite checks the numerical
inequalities with integers and fractions.

## Why the two keys agree

For each allowed prime, the starting curve and the curves reached by the
[CSIDH action](https://joostrenes.nl/publications/csidh.pdf) have order
\(p+1=4\prod_i\ell_i\) on both the curve and twist. Each odd factor occurs
once. Multiplication by \((p+1)/k\) leaves order dividing the selected product
\(k\). After isolating an odd prime, a nonzero point therefore has the exact
required order. A quotient advances the signed exponent and carries the
remaining point to the new curve. A missing component leaves that exponent
unchanged. All odd steps preserve the marked two-torsion point.

Each completed action applies precisely its original vector. Retrying an
exhausted action keeps both that vector and its input. The actions commute,
so the two parties hash identical encodings of the same joint coefficient
with the same public transcript.

## Why validation works

On each draw every prime recorded in \(d\) divides the order of the same
point. A finite point at zero is two-torsion and cannot witness odd order.
For a nonsingular input curve or its twist, the Hasse interval has width
\(4\sqrt p\). Both the actual order and \(p+1\) are multiples of \(d\).
If \(d^2>16p\), at most one such multiple is in that interval. Consequently
the order is \(p+1\). An honest input cannot produce a rejection. A point
with too few witnessed factors can still consume an attempt.

## Conservative bound on resource aborts

Let \(L\) be the field width, \(M=(p+1)/4\) and \(N=256^{L+16}\).
Reducing an \(L+16\) byte sample has total variation distance at most
\(p/(4N)<2^{-130}\) from a uniform field element. Write \(\delta=2^{-130}\).

**Validation.** For a uniform group element the odd primary components are
independent. The chance that the component for \(\ell\) is zero is \(1/\ell\).
Thus the expected product of the missing odd primes is
\(\prod_\ell(2-1/\ell)\). The same bound holds on the twist. Each non-root
coordinate describes a pair of opposite points on exactly one of these two
curves. Accounting separately for up to three roots and using Markov's
inequality on the missing product gives the following upper bound per draw.

\[
  \frac{3}{p}+\frac{p+1}{p}\frac{4\lceil\sqrt p\rceil}{M}
  \prod_\ell (2-1/\ell)+\delta < 1/64 .
\]

The inequality holds for all 64 fields. Each validation therefore exhausts
its budget with probability below \(2^{-384}\).

**Action.** While work remains, take the first nonzero exponent. On its
chosen side at least \((p+1)(1-1/\ell)\) points have a nonzero component at
that prime. Each pair gives a distinct non-root coordinate. Conditional on
all past draws, the probability of at least one step is therefore at least
\((p+1)/(3p)-\delta>1/4\). If the initial sum of absolute exponents is
\(D>0\), there are \(64(D+n)\) draws. Count a draw as successful if it
advances any step and count all draws after completion as successes.

For the resulting count \(S\), each conditional factor in the expectation of
\(2^{-S}\) is at most \(7/8\). An exhausted attempt has \(S\le D-1\), so

\[
 \Pr[\text{exhaustion}]\le 2^{D-1}(7/8)^{64(D+n)}
 < 2^{-11D-12n-1}\le 2^{-144}.
\]

The zero vector finishes immediately. Fresh coins on the one allowed retry
give a two-attempt bound below \(2^{-288}\), conditional on the same input.

**Entire exchange.** At most 148 secret coordinates each have a rejection
probability of \(3/256\) per draw. Taking a union bound over coordinates,
two validations and four actions gives

\[
  148(3/256)^{32}+2\cdot2^{-384}+4\cdot2^{-288}<2^{-198}.
\]

This bounds the stated internal sampling limits. It gives no hardness estimate
or service availability guarantee. A worker deadline or memory limit can fail
independently and must be recorded as a separate operational outcome.

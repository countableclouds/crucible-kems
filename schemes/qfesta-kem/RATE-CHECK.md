# A short check of the two search rates

A reviewer can test all 64 rates with one fresh random draw and verify
10,240 reported successes. The check can be answered by someone else.
Even if that person chooses the best possible answer after seeing the draw,
the probability of accepting any rate at or below $2^{-14}$ is less than
$2^{-566}$. This is a soundness bound over the reviewer's randomness.
The underlying rates are fixed numbers. Replaying a saved transcript
cannot certify how its random input was chosen.

The [agreement calculation](CORRECTNESS.md#5-sampling-and-finite-caps)
needs a lower bound on the chance of success in **one trial**. The two
searches use different degrees at each level. A low rate could make a
bounded search run out of attempts, even if every successful exchange
agrees. Here the rate includes orientation and uses the ideal uniform
intervals. The agreement calculation covers integer-draw exhaustion
separately.

## Running a review

1. Fix the settings, specification, predicate and [verifier](../../tests/fixtures/qfesta/rate_check.py) before the draw. The verifier checks the three input files against pinned digests. Review its code as well.
2. Have the verifier draw a fresh vector and keep the original file.
   The person finding witnesses needs only a copy. Keep the first draw
   even if the response is missing, incomplete or rejected. Unrecorded
   retries and responder-chosen vectors invalidate the error bound.
3. Verify the answer against the retained vector. Every row must supply
   exactly 160 distinct indices in increasing order. A rejected or missing
   answer leaves the test inconclusive. The verifier can compute the answer
   locally, including after an interrupted run, with the same vector.

Run with Python 3.11 or later from the schemes repository root.
The commands create local files in a new temporary directory.
They use public parameters and no participant data.

~~~sh
F=tests/fixtures/qfesta
T=$(mktemp -d)
python3 -B "$F/rate_check.py" draw "$T/coins.json"
python3 -B "$F/rate_check.py" answer "$T/coins.json" "$T/hits.json"
python3 -B "$F/rate_check.py" verify "$T/coins.json" "$T/hits.json"
~~~

## Turning a field element into a trial

Write $L=4r(N-r)$, $H=\lfloor L/p\rfloor$, $R=\lfloor\sqrt H\rfloor$
and $A=2R+1$. For the first coordinate $z$ let
$T_z=\lfloor\sqrt{H-z^2}\rfloor$ and $B_z=2T_z+1$.
The ordered pair $(z,w)$ has probability $1/(A B_z)$ for
$|z|\le R$ and $|w|\le T_z$. Interchanging the coordinates can change
that probability.

For $M=2^{521}-1$, number the field elements from $0$ through $M-1$.
Give each $z$ a consecutive block of $\lfloor M/A\rfloor$ elements.
Divide that block into $2B_z$ equal integer subblocks, one per $w$ and
parity label. Discard leftover positions at both divisions. Each subblock
has exactly

$$
\left\lfloor \frac{\lfloor M/A\rfloor}{2B_z}\right\rfloor
=\left\lfloor\frac{M}{2A B_z}\right\rfloor
$$

positions. Reject an entire pair unless the
[integer predicate](constructions/qfesta-split-v1/setup/check_lower_bounds.py)
finds a sufficient representation for $v=L-p(z^2+w^2)$ using the specified
factor tests. For even $v$, both labels count. For odd $v$, only label
zero counts. The labels measure mass. They do not prescribe which swap
bit must work.

Indeed, $v\equiv z^2+w^2\bmod 4$. When $v$ is even, a two-square
representation forces both components to have the required parities.
When $v$ is odd, the predicate ensures an odd factor with a fair
orientation. Swapping that factor interchanges the final parities.
Thus the credited mass is at most the true success mass at each pair.
For a uniform field element, the probability $q$ of a hit satisfies
$q\le s$, where $s$ is the specified trial rate. Truncation only discards
mass. Even counting all possible labels, it discards less than
$2A^2/M<2^{-258}$ for every row.

## Why 128 independent coefficients suffice

The verifier draws 128 independent uniform elements $a_j$ of the field.
The implementation uses the operating system's random source and rejects
the all-ones 521-bit string. The theorem assumes uniform independent
draws. At index $i$ in $0,\ldots,65535$ evaluate

$$
U_i=\sum_{j=0}^{127}a_j\binom ij \pmod M.
$$

The polynomials $\binom{x}{j}$ form a basis of the polynomials of
degree below 128, since the leading coefficients $1/j!$ are nonzero.
Values at any 128 distinct indices uniquely determine such a polynomial
by interpolation. Therefore any 128 of the values are independent and
uniform. This is the polynomial construction in
[Vadhan, §3.5.5](https://people.seas.harvard.edu/~salil/pseudorandomness/basic.pdf#page=23).
The verifier evaluates it by adding forward differences, using Pascal's
identity. No expansion of a short seed by a cryptographic hash is needed.

For completeness, the checker verifies primality of $M$ by starting
at $4$ and iterating $u\mapsto u^2-2$ modulo $M$ 519 times, obtaining
zero. To see why this suffices, let $\ell$ be a prime divisor of $M$.
It exceeds three. In a field of size $\ell^2$ take
$\alpha=2+\sqrt 3$ with inverse $2-\sqrt 3$. After $j$ steps the value
is $\alpha^{2^j}+\alpha^{-2^j}$. At zero this gives
$\alpha^{2^{520}}=-1$, so the order of $\alpha$ is $2^{521}$.
Consequently $\ell^2-1\ge 2^{521}$, forcing every prime divisor to
exceed $\sqrt M$.

## Bounding a false pass

For a fixed row let $X$ count all hits in $n=65536$ positions, even if
the responder stops early. A valid answer implies $X\ge h=160$.
For $k=128$, each fixed set of $k$ distinct positions consists entirely
of hits with probability $q^k$. Counting such sets gives

$$
\mathbb E\binom Xk=\binom nk q^k,\qquad
\Pr[X\ge h]\le \frac{\binom nk}{\binom hk}s^k.
$$

The verifier checks both of the following strict inequalities with
integer arithmetic. The factor 64 is a union bound over the fixed rows.
The same polynomial can be used across rows without assuming that the
rows behave independently.

| Rate at or below | Probability that any such row supplies 160 hits |
| --- | --- |
| $2^{-14}$ | less than $2^{-566}$ |
| $2^{-12}$ | less than $2^{-310}$ |

A fresh review also gives a joint guarantee. For any fixed release with
the other [agreement hypotheses](CORRECTNESS.md) in force, the chance
that this test accepts **and** a subsequent honest exchange fails is at
most

$$
2^{-566}+2e^{-128}+8(3/4)^{1024}+2^{25-256}<2^{-128}.
$$

If a rate is too low, acceptance alone has the stated small probability.
Otherwise the ordinary agreement bound applies. This joint event includes
the random review. It gives no bound on the conditional failure rate of
a fixed release merely because one test result is already known. It also
says nothing about recovery difficulty or hosted response times.

## When a complete answer exists

A high probability of a complete answer requires a margin above the
minimum. If every true rate is at least $1/256$, the chance that even one row has fewer than 160 hits is
below $2^{-22}$. If every rate is at least $1/160$, it is below
$2^{-134}$. These are conditional design guarantees. The saved run does
not establish either rate.

The [exact orientation calculation](NORM-RATE.md) shows that the
predicate and parity labels account for the entire trial probability.
Only field-slot rounding is lost. Thus $s-2^{-258}<q\le s$.
In either example take $b$ equal to 257 or 161, respectively, so that
$q\ge1/b$. In the proof, independently keep each hit with probability
$1/(bq)$. This can only reduce the count. The retained indicators $Z_i$
are 128-wise independent, each with mean $1/b$.

Let $Y=\sum_i Z_i$ and take $k\le64$. Write $P_k(y)$ for the coefficient
of $t^k$ in

$$
(1-(b-1)t)^y (1+t)^{n-y}.
$$

Then $P_k(Y)$ is the sum over $k$-element subsets of the products of
$1-bZ_i$ on those subsets. This is the elementary symmetric form of the
Krawtchouk polynomial, up to normalization. See
[Griffiths, Theorem 1](https://arxiv.org/pdf/1603.00196#page=4).
In its square, any two distinct subsets leave a factor of mean zero.
At most $2k$ indicators occur, so their expectations factor. Identical
subsets contribute $(b-1)^k$. Consequently

$$
\Pr[X<160]\le\Pr[Y<160]\le
\frac{\binom nk(b-1)^k}{\min_{0\le j<160} P_k(j)^2}.
$$

The [integer tests](../../tests/test_qfesta_rate_law.py) evaluate all
160 denominator candidates at $(b,k)=(257,12)$ and $(161,64)$ and
multiply by 64 for the simultaneous claims. This bounds the chance of
insufficient hits. A responder could still decline to answer.

## What a saved transcript proves

Distinct random indices can select the same pair. At the first level,
for example, the 160 key-generation hits use just two pairs after
identifying signs and order. Repeats are valid in the sampling test.
Each pair counts only once in a deterministic certificate.

The [test for the saved example](../../tests/test_qfesta_rates.py)
deduplicates the hits, restores the signs, weights both orders and
checks the representation predicate again. Across the 64 rows this
gives 9,325 nonnegative unordered pairs and 74,528 signed ordered
pairs. Rounding each contribution down in units of $2^{-384}$ proves
that every rate exceeds $2^{-247}$. Thus every search has a successful
input, even independently of how the example was chosen. The much higher
$2^{-14}$ target needs separate evidence.

## What still needs a deterministic argument

Listing individual successful pairs cannot scale to the endpoint.
Set $m=\lfloor R/2^{15}\rfloor$ and allow **all** trials with
$|z|>R-m$ to succeed, for a total mass of $2m/A$.
Each remaining ordered pair has mass at most $1/(A B_{R-m})$.
A single nonnegative unordered pair accounts for at most eight signed
ordered pairs. Thus a list proving the $2^{-14}$ floor needs at least

$$
\left\lceil\frac{(A-2^{15}m)B_{R-m}}{8\cdot 2^{14}}\right\rceil
$$

entries even with perfect selection and no parity losses.
At level 32 that exceeds $2^{101}$ for key generation and $2^{232}$
for encryption. This lower bound concerns individual-pair lists.
A proof that counts whole classes of pairs could avoid it.

One possible sufficient class uses prime remainders. Even before requiring
the disk and parity conditions, all such remainders lie in the progression
$L\bmod p$ below or at $L$. At every setting $(p-1)^2>L$.
The main term $\operatorname{li}(L)/(p-1)$ in a familiar explicit
prime-counting bound is then smaller than its error allowance, which
already exceeds $\sqrt L$. See
[Ernvall-Hytönen and Palojärvi, Corollary 2](https://arxiv.org/pdf/2003.01925#page=2)
under the generalized Riemann hypothesis. For these $L$ one can use
$\operatorname{li}(L)<L$. This specific route gives no positive count.
The predicate can also accept composites, so a different counting
argument could still succeed.

## Replaying the local example

The saved [draw](../../tests/fixtures/qfesta/rate-challenge.json)
and [response](../../tests/fixtures/qfesta/rate-response.json) were
generated after fixing the check in local commit
`443b5ea143d0611f573ed0e9ce98151412071dd1`.
The example passes every row. The short verification uses only Python.

~~~sh
F=tests/fixtures/qfesta
python3 -B "$F/rate_check.py" verify "$F/rate-challenge.json" "$F/rate-response.json"
~~~

The [implementation cross-check](../../tests/fixtures/qfesta/replay_rate.py)
converts the polynomial to ordinary powers and evaluates it directly.
It reconstructs the disk points and tests each with the native sampler
twice, toggling just the first swap. Of 20,480 calls, 13,610 produced an
integer satisfying the full norm equation. The other 6,870 took the
predicted parity rejection. This reuses the same indices.

~~~sh
T=$(mktemp -d)
cc -O3 -std=c11 -Iimplementations "$F/norm_driver.c" $(pkg-config --cflags --libs libcrypto) -o "$T/norm"
python3 -B "$F/replay_rate.py" "$T/norm" "$F/rate-challenge.json" "$F/rate-response.json"
~~~

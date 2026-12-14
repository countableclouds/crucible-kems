# What to count in a QFESTA norm search

Each attempt draws two coordinates and may then make random sign and
swap choices. On the 64 prescribed disks, the coordinates alone determine
whether **all, half or none** of the orientations work. This gives an
exact expression for the success rate. Evaluating the sum at the larger
settings is a separate problem.

The calculation concerns one ideal trial of the
[specified algorithm](constructions/qfesta-split-v1/specification.txt),
before charging for exhausted interval draws. It assumes exact arithmetic
and the checked prime table. The [agreement argument](CORRECTNESS.md)
accounts for the other steps of an exchange.

## The factor test

Write $L=4r(N-r)$ for either degree, $H=\lfloor L/p\rfloor$ and
$v=L-p(z^2+w^2)$. Then $v>0$ since $p$ does not divide $L$.
Define $G(v)$ by the following test.

1. Remove the first 100 primes. Reject if a prime congruent to 3 modulo 4
   occurs to odd order. The finite table in the
   [original checker](constructions/qfesta-split-v1/setup/check_lower_bounds.py)
   verifies the representation test for each of the other small primes.
2. Accept if the remaining cofactor $m$ is one. Otherwise require $m\equiv1\bmod 4$.
   Find the **first** $c$ from 2 through 257 with Jacobi symbol
   $(c/m)=-1$. If there is none, reject.
3. Accept exactly when $c^{(m-1)/2}\equiv-1\bmod m$.

The last test can pass for composite $m$. For example,
$873181=661\cdot1321$ passes with $c=2$.

**Why no Euclidean check remains.** Step 3 gives a root $b$ of $-1$
modulo $m$ by taking the power $(m-1)/4$ and choosing the smaller sign.
Start with remainders $r_{-1}=m,r_0=b$ and coefficients $t_{-1}=0,t_0=1$.
At a Euclidean step with quotient $a$ put
$r_{j+1}=r_{j-1}-a r_j$ and $t_{j+1}=t_{j-1}+a t_j$.
Induction gives

$$
r_{j-1}t_j+r_jt_{j-1}=m,\qquad r_j\equiv(-1)^j b t_j\pmod m.
$$

Take the first $j$ with $r_j^2\le m$. This happens before zero because
$\gcd(b,m)=1$. Each two steps reduce the remainder by at least a factor
of two, so the specified iteration limit suffices. Since
$r_{j-1}>\sqrt m$, the first identity gives $0<t_j<\sqrt m$. The second
shows that $r_j^2+t_j^2$ is divisible by $m$. It is positive and below
$2m$, hence equals $m$. This proves the square test succeeds even for a
composite cofactor. For background on the algorithm see
[MIT 18.783, problem 1](https://ocw.mit.edu/courses/18-783-elliptic-curves-fall-2025/mit18_783_f25_pset02.pdf#page=1).

## Why the orientation weight is exact

There is a possible exception to a parity argument. If everything were
removed in pairs, the sampler would have no random orientation. Then
$v$ would be a square, say $u^2$, with $u^2\equiv L\bmod p$ and
$0<u\le\sqrt L$. This cannot happen here.

For $p\equiv3\bmod4$, compute $a=L^{(p+1)/4}\bmod p$. On 30 disks,
$a^2\equiv-L\bmod p$, so there is no square root of $L$. On the other
34 disks, $a^2\equiv L\bmod p$ and $\min(a,p-a)^2>L$ in every case.
This check only needs the two degrees and the public prime at each level.
These two counts classify residues and have no relation to the number of
completed lower bounds.

If $G(v)$ accepts, Gaussian multiplication gives $X^2+Y^2=v$ in every
orientation. Since $v\equiv z^2+w^2\bmod4$, an even $v$ forces the required
parities $X\equiv w$ and $Y\equiv z$ modulo two. For odd $v$ each factor
has odd norm. Its coordinates modulo two are either $(1,0)$ or $(0,1)$.
Toggling the first swap interchanges the final parities, regardless of
all remaining choices. Exactly half the orientations work.

## The exact rate

Set $R=\lfloor\sqrt H\rfloor$, $A=2R+1$ and
$B_z=2\lfloor\sqrt{H-z^2}\rfloor+1$. The probability $s$ is

$$
s=\sum_{z^2+w^2\le H}
\frac{\mathbf 1_{G(v)}(2-(v\bmod 2))}{2A B_z}.
$$

All signed, ordered pairs count. Exchanging $z,w$ can change the denominator.
For a direct check, the [enumerator](../../tests/fixtures/qfesta/count_rates.py)
computes the [exact fractions](../../tests/fixtures/qfesta/small-rates.json)
for the 13 disks with $H\le10^6$. They cover key generation through
Level 12 and encryption at Level 1. The probabilities range from
3.24% to 6.58%, rounded to two decimal places. No extrapolation to
larger settings is intended.

Those disks contain 6,612,525 signed ordered pairs. After grouping by
signs and order, 772,659 representatives always fail, 44,784 succeed on
one swap and 11,878 succeed on both. The optional native replay evaluates
both swaps for every representative, including predicted failures, and
checks the norm equation on each success. All 1,658,642 outcomes matched.

## A smaller sufficient question

One way to certify $s\ge 2^{-14}$ avoids both the angular weights and most
of the factor tests. Let $P$ be the product of the first 100 primes and
$r_2(n)$ the number of signed ordered pairs with $z^2+w^2=n$. Write
$v_n=L-pn$. Set $I(n)=1$ when both of the following hold and $I(n)=0$
otherwise.

* $\gcd(v_n,P)=1$.
* $2^{(v_n-1)/2}\equiv-1\bmod v_n$.

Count the signed pairs that pass these two tests in a single residue class.

$$
C=\sum_{\substack{1\le n\le H\\n\equiv1\bmod8}}
 r_2(n) I(n).
$$

Here $p\equiv7\bmod8$ and $L\equiv4\bmod8$, hence $v_n\equiv5\bmod8$.
The Jacobi symbol $(2/v_n)$ equals $-1$. The first eligible base is
therefore 2. Every term counted works for half the orientations. Since
$B_z\le A$, we get $s\ge C/(2A^2)$. Thus it would suffice to prove

$$
8192 C\ \ge\ A^2.
$$

Restricting further to primes $v_n>541$ also works by Euler's criterion.
A count of such primes alone would omit the weight $r_2(n)$, which can
be zero. This sufficient condition need not hold even when the actual
sampler works. On the first key-generation disk $C=0$, while the true
rate is $54/1183$. On the third, $C=32$ already suffices.

The protocol is unchanged. This is one possible target for a counting
argument. A proof may instead use the exact sum,
a different subset, or a verified bound covering many pairs at once.
See the [randomized check](RATE-CHECK.md) for the distinct guarantee
available without completing that count.

## What transfers to the earlier proposal?

The [published revision 10](https://crucible.fail/#notebook?note=070dcc3d-047a-4ac0-ad59-49339f267a76&revision=10&sha256=a13e049e25db0c410a044281b309c2e24f3e1750a9ac49183b474b7df06edc02)
uses the same $N=2^{390}$, $p=165N-1$ and degrees as the largest Split
setting. It has the same ordered intervals and parity rule. The same
square exclusion applies. In its version of $G$, after removing the
small factors, a remaining $m>1$ must be a proven prime congruent to 1
modulo 4. Split instead checks the first eligible base and its modular
power. The composite example above distinguishes the factor tests.
It need not occur on either particular disk.

One sufficient count would cover both algorithms. In the last sum keep
only $n$ for which $v_n>541$ is prime. Then $v_n\equiv5\bmod8$ and
the first base 2 works in Split. The published routine also accepts
this prime for the sum of two squares. If that restricted count meets
the same inequality for a degree, it certifies the one-trial minimum
for both samplers at that degree.

The [optional replay](../../tests/fixtures/qfesta/replay_endpoint.py)
checked the same 160 reported hits per degree against the published
routine, using its original primality check. In both implementations
the number of successful swaps was one on 111 pairs and two on 49 pairs
for key generation. For encryption the counts were 108 and 52.
The multiplicities matched on each pair. This comparison uses the
[saved draw](RATE-CHECK.md). It establishes neither equality of the two
distributions nor a separate rate guarantee for the earlier proposal.

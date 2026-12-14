# How evenly do the first CSIDH levels sample curves?

In this progression, a level specifies how many primes participate in the
action. Each additional prime gives the sender eleven times as many exponent
vectors. Several vectors can lead to the same curve.

For the first three levels **every ideal class occurs**. For any collection
of classes, the probability of landing in that collection differs from its
uniform probability by at most 0.23 percentage points. Level 3 is closer to
uniform than Level 2. The number of primes alone does not predict the bias.

| Level | Primes | Classes | Vectors per class, min–max | Distance from uniform | Collision ratio |
|---:|---:|---:|---:|---:|---:|
| 1 | 11 | 7,617,567 | 37,093–37,814 | 0.1150% | 1.00000765 |
| 2 | 12 | 59,617,257 | 51,987–53,295 | 0.2285% | 1.00002667 |
| 3 | 13 | 455,664,105 | 74,995–76,451 | 0.1005% | 1.00000609 |

The experiment counts independent uniform exponents in $[-5,5]$ before
any implementation limit can interrupt the action. It uses the simply
transitive [CSIDH action](https://joostrenes.nl/publications/csidh.pdf).
It measures the diversity of one public curve. It neither measures recovery
cost nor assigns security bits. Conditioning on successful execution of
a bounded sampler is a separate question. See [honest completion](CORRECTNESS.md).

At the other endpoint the picture changes. Level 64 uses the CSIDH-512 field.
Using the [class number reported by CSI-FiSh](https://github.com/KULeuven-COSIC/CSI-FiSh/blob/master/classgroup_data/class%20number),
$11^{74}/h$ is about 0.45406. Even if every vector had a different image, at
least 54.59% of the classes would still be missed. This gives a lower bound
on total variation there. The actual distance may be larger.

## Reproducing the counts

Run the [optional verifier](../../tests/fixtures/csidh/distribution.py)
from the repository root with SageMath 10.1, PARI 2.15.2 and NumPy.

~~~sh
sage -python tests/fixtures/csidh/distribution.py
~~~

The program prints ten JSON records. The first three include exact rational
distances and ordered collision counts. It uses two temporary count arrays
with a combined peak below 925 MB, plus the interpreter and temporary blocks.
It saves no table indexed by classes. The program requires assertions.

## Checking the class numbers

Write $p=4\prod\ell_i-1$. The field discriminant is $-p$. Its order of
conductor two, used by the action, has discriminant $-4p$. Since $p>3$
and $p\equiv3\bmod 8$, the prime 2 is inert and both orders have the same
units. The [class number formula for orders](https://warwick.ac.uk/fac/cross_fac/complexity/people/students/dtc/students2013/klaise/janis_klaise_ug_report.pdf#page=3)
gives $h(-4p)=3h(-p)$.

The table lists a verified subgroup of size $H$ in discriminant $-p$ and
an upper bound $U$ on the full group in that discriminant. The last column
is the size of the acting group.

| Level | Primes | $H$ | $U$ | $h(-4p)$ |
|---:|---:|---:|---:|---:|
| 1 | 11 | 2,539,189 | 3,761,631 | 7,617,567 |
| 2 | 12 | 19,872,419 | 34,308,280 | 59,617,257 |
| 3 | 13 | 151,888,035 | 276,937,328 | 455,664,105 |
| 4 | 14 | 1,231,035,141 | 2,488,743,119 | 3,693,105,423 |
| 5 | 15 | 7,095,936,453 | 15,184,971,630 | 21,287,809,359 |
| 6 | 16 | 63,522,014,781 | 144,851,070,039 | 190,566,044,343 |
| 7 | 17 | 635,043,315,085 | 1,543,112,521,974 | 1,905,129,945,255 |
| 8 | 18 | 4,253,267,245,423 | 10,395,522,194,313 | 12,759,801,736,269 |
| 9 | 19 | 27,762,800,455,143 | 71,676,637,368,402 | 83,288,401,365,429 |
| 10 | 20 | 367,370,168,617,933 | 992,693,242,112,695 | 1,102,110,505,853,799 |

**Lower bound.** The witnesses give the first two coefficients of each
positive definite form. Recover the third from its discriminant. For an
asserted order $m$, check that the $m$th power is principal and that the
$m/q$th power is nonprincipal for every prime divisor $q$ of $m$. At $n=19$
there is a second generator of order three. Its subgroup intersects the
first trivially, as verified by comparing the order-three elements.

**Why a factor of three suffices.** Each class has a
[unique reduced representative](https://www.math.uni-hamburg.de/personen/charlton/teaching/primes_17/primes.pdf#page=36)
with $|b|\le a\le c$, using the positive sign of $b$ on the boundary.
Inversion changes $b$ to $-b$. Here $b$ is odd. A self-inverse class thus
has $|b|=a$ or $a=c$. The first case forces $p=a(4c-a)$ and hence $a=1$.
The second gives $p=(2a-b)(2a+b)$, impossible for $a>1$. Only the identity
is self-inverse. The class number is odd, so a proper multiple of the odd
subgroup order would be at least $3H$.

**Upper bound.** Set $X=\lfloor\sqrt{p/3}\rfloor$ and
$B=\lfloor\sqrt X\rfloor$. A reduced form has $a\le X$ and $a$ is odd
since $4ac=b^2+p\equiv4\bmod 8$. A prime dividing $a$ must split, because
$b^2\equiv-p\bmod a$ and $a<p$. For each such odd prime power there are two
roots. Thus at most $2^{\omega(a)}$ reduced forms occur for a fixed $a$,
counting boundary signs only once. This is bounded by the number of positive
divisors of $a$.

It suffices to bound ordered products $uv\le X$ whose factors avoid all
inert primes. Let $S$ be the odd integers through $B$ left after sieving
out inert factors. Let $G(y)$ count odd integers through $y$ that avoid
the selected inert primes up to 180,000. Every allowed pair has a member
in $S$. Pairs with both entries in $S$ are counted twice. Therefore

$$
h(-p) \le 2\sum_{u\in S}G(\lfloor X/u\rfloor)-|S|^2.
$$

For the short ranges the verifier counts directly. In longer ranges it takes
the best of five upper bounds from subsets of the sieve. For a subset of $r$
odd primes with sum of reciprocals between $L$ and $V$, inclusion–exclusion
through pairs gives

$$
G(y)\le \frac y2(1-L+V^2/2)+\frac{1+r+\binom r2}{2}.
$$

Indeed, the count of odd multiples of an odd $d$ differs from $y/(2d)$
by at most one half. The sum of the pairwise reciprocal products is at
most $V^2/2$. All rounding is outward with integers. The resulting bound
satisfies $H\le U<3H$ for each row. This proves $h(-p)=H$ independently of
heuristic class-group searches.

## Counting multiplicities

For the first three fields PARI suggests coordinates using the ray class
group modulo two. The verifier works back in discriminant $-4p$. It checks
the orders and independence of the proposed generators and verifies that
each step composes to the reduced form $(\ell,2,(p+1)/\ell)$. Choosing the
opposite prime above $\ell$ has the same effect on this symmetric distribution.
The third group is $C_{151888035}\times C_3$. Treating it as cyclic would
change the calculation. The product of the chosen classes also satisfies
the [order-three relation](https://opencryptology.org/2019/1209).

Start with count one at the identity. For each step $s$, replace the count
at $g$ by the sum of the previous counts at $g-ts$, for $-5\le t\le5$.
This counts all choices exactly, by induction. Inversion symmetry lets the
verifier keep one count per pair. It checks the total $11^i$ after each
round and bounds the integer accumulators before narrowing them.

Let $c_g$ be the final counts, $T=11^n$ and $h=h(-4p)$. The distance
reported above is $\sum_g |hc_g-T|/(2hT)$. The ordered pair count is
$\sum_g c_g^2$. Dividing its probability by the uniform probability $1/h$
gives the collision ratio $h\sum_g c_g^2/T^2$.

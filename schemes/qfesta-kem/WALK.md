# QFESTA Split · the ternary walks and the stored marks

This is the part of the [agreement argument](CORRECTNESS.md) between the
binary quotients and the final hash. Work over $k=\mathbb F_{p^2}$.
Assume exact arithmetic, the checked setup, successful bounded draws
and the polarized quotient convention in [the chain argument](QUOTIENT.md).
The claim is about one honest exchange. The native arithmetic and its
translation into bytes still need implementation review.

## 1. A ternary step has all three choices

The [walk](../../implementations/qfesta_radical.h) starts with a rational
point $T=(r,s)$ of order three on $Y^2=X^3+cX^2+X$. This is an
inflection point, with $s\ne0$. Translate by $T$ and subtract the tangent.
The coordinates $x=X-r$, $y=Y-s-ax/2$ give

$$
 y^2+axy+by=x^3,\qquad a=(3r^2+2cr+1)/s,\quad b=2s .
$$

Indeed the constant and linear terms cancel by the curve and tangent
equations, and the quadratic term vanishes because $3T=0$.
Nonsingularity gives $b\ne0$ and $a^3-27b\ne0$. The same conditions
will hold after every step.

Put $Y_0=2y+ax+b$,
$u=x+ab/x+b^2/x^2$ and $v=u'(x)Y_0$. Direct expansion gives

$$
 v^2=4u^3+a^2u^2-18ab u-4a^3b-27b^2.
$$

The map is defined over $k$. The function $u$ has double poles exactly
at infinity and the two points above $x=0$. Since a Weierstrass
x-coordinate has degree two, this is a degree-three map. It takes
infinity to infinity and hence is an isogeny with precisely that kernel.
Nonsingularity of the target also follows from the next identities.

For any geometric root $w^3=-b$ take

$$
 \delta=aw-3w^2,\qquad A=a-6w,\qquad B=9b-a\delta .
$$

The same cubic becomes $4(u+\delta)^3+(A(u+\delta)+B)^2$. In fact

$$
 B=-w(a^2-3aw+9w^2),\qquad
 A^3-27B=(a+3w)^3,\qquad
 a^3-27b=(a+3w)(a^2-3aw+9w^2).
$$

In particular $B(A^3-27B)\ne0$. For this choice of $w$, the translated
curve is again in Tate form and has a flex at the new origin of the
affine coordinates. Its image back on the common quotient is a point
of order three with $u=-\delta$. Two distinct roots could give the same
$u$ only if $a=3(w_i+w_j)=-3w_k$, which the last identity excludes.

The quotient has Frobenius $[-p]$ and $3\mid p+1$, so **every** point
of order three on it is rational. Frobenius fixes all three of those
distinct $u$ values. Because the expression for $\delta$ is defined
over $k$, it fixes each $w$. Thus all three cube roots exist in $k$
at every step. This addresses the field-of-definition issue in the
[radical formulas of Nakagawa and Onuki, Appendix, pp. 31–32](https://opencryptology.org/2023/1468/versions/20260428T172000Z.pdf#page=31).
The [field routine](../../implementations/qfesta_field.h) raises a
cube to the inverse of three modulo $(p^2-1)/3$. That inverse exists
because $p+1=3fN$ with $3\nmid fN$ and $3\nmid p-1$. Multiplication
by either nontrivial cube root of unity gives the other two choices.

## 2. Normalization preserves an ordered basis

The two marks and their sum have full order $N$, a power of two.
An odd-degree isogeny preserves that order. None can meet a pole of
the walk. Homogenizing $u+\delta$ gives exactly the numerator
$X^2(X+\delta Z)+Z^2(abX+b^2 Z)$ and denominator $X^2Z$ used by
`walk3`. Completing the square in the last Tate equation gives
the monic coefficients $a^2/4,ab/2,b^2/4$, with $a,b$ now the last
pair of coefficients.

Let $C$ be the order-four multiple of the first mark. Translate the
root $x(2C)$ to zero, and divide by $x(C)-x(2C)$. By the
[square calculation](QUOTIENT.md#2-when-to-stay-on-a-product)
this is a square scale and the coefficient of the linear term becomes
one. The order-four multiple now has x-coordinate one. An odd multiple
preserves this x-coordinate since it acts by either sign on a point
of order four. The same argument covers `align_first` before the walk.
The x-coordinate of the sum fixes the relative sign of the two marks by
[the simultaneous sign argument](QUOTIENT.md#5-returning-to-a-product).
Choosing one orientation of the first mark then fixes the second.
A simultaneous negation is a curve automorphism and leaves the pairing
unchanged.

## 3. Three scalars suffice to store both marks

The [codec](../../implementations/qfesta_codec.h) uses a repeatable
ordered basis $U,V$ selected from the curve coefficient. On successful
draws the two top doubles are different nonzero two-torsion points.
Thus $U,V$ are a basis and $g=e_N(U,V)$ has order $N$.
For $R=aU+bV$ of full order, at least one coefficient is odd.
With $a$ odd, $e_N(R,V)=g^a$ uses independent inputs. If $a$ is even,
the top double of $R$ equals that of $V$. In this case
$e_N(R,V-U)=g^{a+b}$ gives the sum and $e_N(U,R)=g^b$ gives $b$.
When $b$ is even the analogous sum comes from $e_N(U-V,R)$.
Thus every pairing in `coords` is on independent inputs and all the
exponents are determined modulo $N$.

For clarity, the native doubling-only [Miller evaluation](../../implementations/qfesta_curve.h)
has no exceptional evaluations on such inputs. At step $j$ the point
on the tangent is a multiple $[2^j]P$, while the evaluation point $Q$
lies outside $\langle P\rangle$. The third intersection and both
points on the vertical line are therefore disjoint from $Q$.
For $0\le j<\log_2 N-1$, with Jacobian coordinates $(X,Y,Z)$,
the code's `ell` equals the
affine monic-in-y tangent value times $2YZ^3$. Since the next
$Z'=2YZ$, the ratio of the multiplying terms is precisely the tangent
value divided by $x(Q)-x(2[2^j]P)$. The final vertical line uses
$x(Q)-x([N/2]P)$. The common normalization cancels in the quotient of
the two evaluations and $(-1)^N=1$.

Write the second mark as $cU+dV$. The required pairing gives
$a d-b c$ modulo $N$. If $a$ is odd, store $a,b,c$ and recover
$d=(\det+bc)/a$. Otherwise $b$ is odd, so store $a,b,d$ and recover
$c=(ad-\det)/b$. The coefficient routines recover first the low
bits by projecting to the corresponding order, subtract their
contribution and recurse on the remaining higher bits. The base case
distinguishes the two elements of a group of order two. For the
multiplicative routine conjugation in $k$ gives inversion on these
roots of unity since $p\equiv-1\bmod N$. These facts establish the
round trip on the stated basis, including the signs.

## 4. Same message, same bytes

The [chain calculation](QUOTIENT.md#6-which-factor-carries-the-mark)
recovers $\beta=2m+1$ and hence $m$. Masking by reciprocal odd
multipliers preserves the determinant. Encryption reads the same
framed public key and message in both executions, including leading
zeros, and the [coin tapes](../../implementations/qfesta_coins.h)
start at the same positions. All subsequent choices, including the
basis for each coefficient, repeat. The [adapter](../../implementations/qfesta_adapter.c)
therefore reconstructs exactly the original ciphertext, and both
parties use the same key derivation input. A replay on the same
inputs does not introduce another independent probability of exhausting
a sampler. The failure accounting for fresh draws is in
[the finite-cap analysis](CORRECTNESS.md#5-sampling-and-finite-caps).

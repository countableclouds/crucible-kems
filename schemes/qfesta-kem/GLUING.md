# The missing coordinate in QFESTA Split

**Scope.** This is a proposed local argument for review of
[the native gluing routines](../../implementations/qfesta_theta.h).
It addresses the two exceptional cases in `glue_image`.
The first would leave no visible coordinate. The second leaves a visible
coordinate that requires the other translation. Under the hypotheses below
the first is impossible. The second occurs on valid points and has a
nonzero pivot. The proof also describes how to normalize the two shifts
consistently.

This is one part of [the correctness argument](CORRECTNESS.md#4-where-implementation-review-matters).
The [chain argument](QUOTIENT.md) derives the input conditions from
the two kernels and follows the coordinates through the later steps.
Neither argument assumes that intermediate products are rare.

## Hypotheses and notation

Work over an algebraic closure of a field of odd characteristic. The two
curves are nonsingular and in the stated Montgomery model. The inputs
$U,V$ are pairs of points of order eight. On **each** factor
$D=4U$ and $F=4V$ form a basis of the two-torsion. Use the same letters
for their components when working on one curve. This is the graph case
after the direct product cases have been dealt with. For the comparison
of scales in the last section, assume also that $R=2U$ and $S=2V$
are isotropic for the product four-Weil pairing. This follows from the
analogous eight-Weil condition on $U,V$ by compatibility of the pairings.

All calculations below are exact. The coordinate indices are numbered
from zero in the order used by the code. Write $\oplus$ for exclusive-or.

## Why the same coordinate is always missing

On one factor write $y^2=f(x)$, where $f$ is monic cubic. Let $d=x(D)$
and $\delta=x(2U)-d$. The tangent law, or addition of $D$ to $2U$,
gives $\delta^2=f'(d)\ne0$. The matrix in `involution` is

$$
M_D=\delta^{-1}
\begin{pmatrix}-d&-1\\d^2-f'(d)&d\end{pmatrix}.
$$

Its transpose sends a point on the line of x-coordinates to its translate
by $D$. In affine coordinates the new value is $d+f'(d)/(x-d)$.
The same formula applies to $F$. Both matrices have square $I$ and trace
zero. If $b=x(F)$ then $f'(d)+f'(b)=(d-b)^2$, so the product has trace
zero. Two traceless two-by-two matrices with a traceless product
anticommute.

Choose a basis on each factor in which $M_D$ is $Z=\operatorname{diag}(1,-1)$
and $M_F$ is the swap $X$. Indeed, applying $M_F$ to a positive
eigenvector of $M_D$ gives a negative eigenvector, and applying it twice
returns the original vector. Use the dual bases for the input coordinates.

The two commuting involutions in `project_plus` become $Z\otimes Z$
and $X\otimes X$. Their common positive line is spanned by $(1,0,0,1)$.
The product of the two unnormalized projectors multiplies this line by
four, so its value on some coordinate vector is nonzero. The four rows
in `glue_setup` now send the Segre vector of $(a:b),(c:d')$ to

$$
(ac+bd',\ ad'+bc,\ ac-bd',\ ad'-bc)
$$

up to one common nonzero factor. Squaring and taking the Hadamard transform
gives, up to another common factor,

$$
\begin{aligned}
C_0&=(a^2+b^2)(c^2+d'^2),\\
C_1&=(a^2-b^2)(c^2-d'^2),\\
C_2&=(2ab)(2cd'),\\
C_3&=0.
\end{aligned}
$$

The change of basis and Hadamard transform are invertible, and squaring
all coordinates cannot annihilate a nonzero vector over a field. Thus
the first three coordinates never vanish together.

## Which translation has a pivot

The zeros have an intrinsic description. On one factor a line coordinate
is fixed by translation by a nonzero two-torsion point $T$ exactly when
$P+T=-P$, or $2P=T$. The three quadratic factors above vanish on the fixed
lines of $ZX$, $X$ and $Z$, respectively. Consequently $C_i$ for
$i=0,1,2$ vanishes precisely when **at least one** component of the input
doubles to the corresponding entry of the table.

| Index $i$ | Required double on that factor |
| --- | --- |
| 0 | $D+F$ |
| 1 | $F$ |
| 2 | $D$ |
| 3, for the completing section below | $0$ |

In particular the origin has exactly one missing index $h=3$. Neither
$U$ nor $V$ has a zero among the first three coordinates, since its
double on each factor has order four. All the nonmissing weights are
therefore nonzero. The `single` fallback cannot occur under these
hypotheses.

Translation by $R$ adds $D$ to the double and swaps indices by
$i\mapsto i\oplus1$. Translation by $S$ adds $F$ and swaps them by
$i\mapsto i\oplus2$. If coordinate 0 or 1 is nonzero, translation
by $R$ gives a nonzero counterpart in the other visible slot. Otherwise
coordinate 2 is nonzero and translation by $S$ gives a nonzero
counterpart in slot 0. This proves the pivot test for every input,
including points at infinity.

The second case occurs exactly when the two doubles are $F$ and $D+F$,
in either order. On each curve a specified double has four halves.
The [elliptic-map test](../../tests/fixtures/qfesta/product_oracle.py)
uses all $2\cdot4\cdot4=32$ marked pairs for five short chains and both
orders at length 390. It checks that no expected marked output on either
factor is fixed by negation. A common factor permutation and one
isomorphism per factor must match both marks. This checks relative
signs wherever distinguishable up to those isomorphisms.

## Why both translations give the same projective scale

This section justifies the completion of the three visible coordinates.
It uses the usual theta-group commutator identity. For background see
[Cremona et al., Explicit n-descent III, §7](https://mathe2.uni-bayreuth.de/stoll/papers/Explicit-Descent-III.pdf#page=31)
and the gluing construction in
[Dartois, Maino, Pope and Robert, §4, Algorithms 8 and 9](https://opencryptology.org/2023/1747/versions/20260428T172000Z.pdf#page=18).

On each curve the three quadratic factors are sections of
$\mathcal O(4[O])$. Complete them with the section represented by
the Weierstrass function $y$. Its zero divisor as a section consists of
the four points of $E[2]$, including $O$. Each of the other three zero
divisors is the four distinct halves of its entry in the table. Take
products of like-indexed sections on the two curves, giving $C_0,C_1,C_2$
as above and $C_3^*$ for the completing section. Unlike the raw fourth
Hadamard output, $C_3^*$ is not identically zero.

The product sections live in the external tensor product of the two
line bundles $\mathcal O(4[O_i])$. Its translation stabilizer is
$E_1[4]\times E_2[4]$, so both translations lift to this bundle.
A lift of translation by $R$ or $S$ permutes these
four sections up to nonzero constants. The divisor table proves this,
since sections with the same divisor differ by a constant. All four
product sections are even under simultaneous negation. In particular
their projective values at $U$ and $-U$ agree, and likewise at $V$ and
$-V$. No coordinate vanishes there.

Let $L_1=C_1(U)/C_0(U)$ and $L_2=C_2(V)/C_0(V)$. The visible coordinates
used by the code are $G=(C_0,C_1/L_1,C_2/L_2)$. Append $G_3=C_3^*$
temporarily. For translation by $R$, evaluate at $-U$. Its image is $U$,
and $G_0(U)=G_1(U)$. Thus the constants in slots 0 and 1 are equal
and can both be normalized to one. The constants on the other transposed
pair are reciprocal by the same evaluation. Evaluating the other lift at
$-V$ gives the analogous conclusion. The actions on coordinate values
therefore have the form

$$
\begin{aligned}
T_R(g)&=(g_1,g_0,r g_3,r^{-1}g_2),\\
T_S(g)&=(g_2,s g_3,g_0,s^{-1}g_1).
\end{aligned}
$$

The commutator of the two lifts is the product Weil pairing or its inverse,
which is one by the isotropy hypothesis. Thus the two linear operators
commute. Comparing their compositions in slot zero gives $r=s$.
Replacing $G_3$ by $rG_3$ makes both actions pure permutations up to
an overall projective factor.

For completeness, $M_D^t$ acts on the line of $2U$ with eigenvalue
$-1$, by substituting $x(2U)=d+\delta$. On both factors this gives
$C_1(R)/C_0(R)=1$. Likewise the line of $2V$ has eigenvalue $-1$ for
$M_F^t$, giving $C_2(S)/C_0(S)=1$. Translating the origin and comparing
the first two slots, then the first and third slots, yields
$L_i^2=C_i(O)/C_0(O)$ for $i=1,2$. This explains the square check in
`glue_setup`.

Finally let $x$ and $y$ denote the visible input and translated coordinates,
each with its own projective factor. For the chosen shift $s$ and common
nonzero slot $i$, the formula

$$
x_h=x_i\,y_{h\oplus s}/y_{i\oplus s}
$$

uses the same scale as the three known entries of $x$. The native routine
multiplies all four entries by the nonzero denominator before the final
Hadamard transform. No choice of inverse square root is needed here.

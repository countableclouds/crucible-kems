# QFESTA Split · following the two marked points

A quotient can land on the expected pair of curves and still transport a
mark incorrectly. The check here is stronger. Both images must arise from
**one polarized map**, up to a single choice of isomorphism on each output
curve. The same isomorphisms must also carry the generators needed for the
rest of the calculation.

This is an argument for independent review. It concerns honest exchanges in
the [fixed construction](constructions/qfesta-split-v1/specification.txt).
It uses the algebraic identities and theorems cited below and assumes exact
field, integer and group operations. It does not prove the C implementation
correct at the machine level or bound the two random searches. See the
[separate agreement and sampling argument](CORRECTNESS.md).

## 1. What must survive each step

Work over $k=\mathbb F_{p^2}$ with $p+1=3fN$ and $N=2^e$. At the
start of a segment, let $A$ be the current principally polarized surface.
The data consist of a basis $P,Q$ for a subgroup
$K\simeq(\mathbb Z/2^l)^2$ isotropic for the product Weil pairing,
and two marks. A hat denotes the polarized dual. Both initial kernels have
these properties by [the two quotient arguments](CORRECTNESS.md#2-why-a-norm-gives-the-requested-degree).
The terminal surface in each case is a polarized product.

Suppose $g$ is the quotient by $K[2]$, with $\widehat g g=[2]$. Then
$g(P),g(Q)$ generate $K/K[2]$, free of rank two modulo $2^{l-1}$.
Isotropy descends **at this smaller order**. For $m=2^l$ and $l>1$,
take any $Q'$ with $2Q'=Q$. Although $Q'$ can have order $2m$,
$gQ'$ is killed by $m$ since $[m/2]Q$ lies in the kernel. Thus

$$
e_{m/2}(gP,gQ)=e_m(gP,gQ')=e_m(P,\widehat g gQ')=e_m(P,Q)=1.
$$

Restricting a basis to lower torsion by multiplying both generators by
the same power of two preserves isotropy by compatibility of pairings.
The successive quotients therefore have exactly the desired kernels.
The image of $A[2]$ is $\ker\widehat g$. It meets $g(K[4])$ trivially,
since a preimage of such an intersection point in $K[4]$ must already
lie in $A[2]$. These are complementary planes when $l\ge2$.

Frobenius is $[-p]$ initially, and it commutes through every rational
isogeny. All the relevant binary torsion through order $N$ and all
three-torsion are rational. A geometric elliptic factor of a polarized
product is the image of an idempotent. That idempotent commutes with
scalar Frobenius and hence descends to $k$. So does any geometric
isomorphism between two such factors. This also handles equal
$j$-invariants. Each new factor has the same scalar Frobenius.

## 2. When to stay on a product

Consider the restriction of the two coordinate projections to $K[2]$.
Isotropy forces the two determinants modulo two to agree. Either both
have rank two or both have rank one, since two rank-at-most-one maps
whose joint map is injective must each have rank one.

* For rank one the kernel is the product of the two projected subgroups.
  Translate each chosen kernel root to zero. On
  $y^2=z(z^2+az+b)$ the map
  $(z,y)\mapsto(z+a+b/z,y(1-b/z^2))$ sends the two poles to infinity
  and gives the quotient with coefficients $-2a,a^2-4b$.
* For rank two the kernel is a graph. If induced by an isomorphism
  $h$ from right to left, the map $(X,Y)\mapsto(X-hY,X+hY)$ kills
  exactly that graph on two-torsion and its adjoint composite is $[2]$.
  The two choices of sign for $h$ swap the outputs. The three nonzero
  two-torsion points prescribe the affine map on the three roots of the
  monic cubics. Its scale is a square because the isomorphism descends.

These are **all** product-to-product possibilities. If a polarized map
between products has $\widehat g g=g\widehat g=[2]$, the degrees in
each row and each column of its matrix add to two. Hence the matrix
has two degree-two entries up to permutation, or it consists of four
isomorphisms. In the second case the first row already identifies the
graph. This proves the test in `direct` in
[the quotient implementation](../../implementations/qfesta_theta.h).
A graph left over after this test has indecomposable quotient, and
cannot occur with only one step remaining.

Here is a useful square test. On an elliptic curve translated as above,

$$
z(2B)=\frac{(z(B)^2-b)^2}{4y(B)^2}.
$$

For any nonzero two-torsion point distinct from the chosen root,
its translated coordinate is therefore square, since it has a rational
half. Applying this identity with a different translated root shows
that the difference between the other two roots is also square, and
$a^2-4b$ is the square of that difference. Both square roots needed
by `quotient2` exist, since $-1$ is square in $k$.
For a half $C$ of the chosen root, $z(C)^2=b$ and $z(C)$ is itself
square because $C$ has a rational half. We will use this again when
recovering a monic equation after splitting.

## 3. Starting a gluing step

We use the convention of [Dartois, Maino, Pope and Robert, §§2.2–2.3](https://opencryptology.org/2023/1747/versions/20260428T172000Z.pdf#page=8).
A level-two theta basis gives four projective coordinates. The two
kernel translations act by diagonal signs and their complements by
permutations. A point of order four over a two-torsion point fixes
the sign of the lift by requiring eigenvalue $+1$ at that point.
Sections and evaluations use transposed matrices.

**Supplying the lifts.** In a graph step the two projected top doubles
are independent on each factor. For $l\ge3$ set
$U=[2^{l-3}]P,V=[2^{l-3}]Q$. These are compatible order-eight lifts
by §1. For $l=2$ take halves of $P,Q$ on each factor. The roots used
by `half4` exist by the duplication formula applied at each root of
the cubic. For an affine point $(x,y)$, choose $s_i^2=x-r_i$ with
$s_1s_2s_3=-y$. Writing $c=\sum_{i<j}s_i s_j$, substitution gives
the half $(x+c,-y-c\sum s_i)$. The routine checks its double.

The product eight-pairing of the resulting $U,V$ squares to the original
four-pairing, so is $1$ or $-1$. In the second case add the first
component of $4V$ to the first component of $V$. This keeps both
doubles and multiplies the product pairing by
$e_2(4U_0,4V_0)=-1$. Thus `compatible_halves` always supplies the
required pairing. The pairing evaluation uses independent inputs on
each factor. No multiple of one used in the doubling loop can equal
the other up to sign.

**Which coordinate basis?** Put $R=2U,S=2V,D=2R,F=2S$, locally
using $D,F$ for points. Index the two factors by 0 and 1. A symplectic
completion of $R,S$ on four-torsion is

$$
W_1=(0,S_1)+D,\qquad W_2=(R_0,0)+F.
$$

Indeed $e_4(W_1,R)=e_4(S_1,R_1)=e_4(R_0,S_0)=e_4(W_2,S)$
is a primitive fourth root by isotropy. The other cross pairings and
$e_4(W_1,W_2)$ are one. The primitive root convention can be reversed
by negating both complementary lifts, which preserves their lines.

Use the matrices of the [coordinate calculation](GLUING.md).
On either factor $M_D^t$ has eigenvalue $-1$ on the line of $R$,
and likewise $M_F^t$ on the line of $S$. The two minus signs cancel on
the product, giving exactly the common positive projection used in
`glue_setup`. On factor 1 the point $S_1+D_1$ has the other eigenvalue
for $M_{F_1}^t$, since $M_{D_1}$ and $M_{F_1}$ anticommute. Likewise
$R_0+F_0$ has eigenvalue $+1$ for $M_{D_0}^t$. The translations for
$2W_1$ and $2W_2$ therefore give the section operators
$I\otimes M_{F_1}$ and $M_{D_0}\otimes I$. Acting on the common
positive section gives exactly rows 1 and 2. Their product gives row 3.
This fixes the order and signs required by the next step.

## 4. Carrying a compatible basis forward

Use the level-two isogeny and duplication identities of
[Dartois et al., §2.2 and §4](https://opencryptology.org/2023/1747/versions/20260428T172000Z.pdf#page=13).
Let $H$ be the four-entry Hadamard transform in code order,
$C(X)=H(X_i^2)$, $O$ the source null and $L$ the dual target null.
If $X$ represents a point and $Y$ its image in **dual** coordinates,
then, projectively,

$$
 C(O)=(L_i^2)_i,\qquad C(X)=(L_iY_i)_i.
$$

The coordinate identities hold as sections even at zeros. The target
coordinates for the next step are $H(Y)$. In the compatible basis
of §3, $g(U),g(V)$ are the two order-four lifts specifying the next
kernel basis. Indeed they double to $g(R),g(S)$, which span
$g(K[4])$, complementary to the dual kernel by §1. They are isotropic
by the same calculation. If $l=2$, apply §1 to the corrected
order-eight subgroup generated by $U,V$ with $m=8$. It has the same
top two-torsion and its doubles generate the original kernel.
In the dual basis their doubles act by
exclusive-or with 1 and 2. The lift convention fixes the affine
vectors at $g(U),g(V)$ with eigenvalue $+1$. This matters because
an arbitrary projective sign at this stage need not keep the next
lift convention. This is the compatible choice in
[§4.1, pp. 16–17](https://opencryptology.org/2023/1747/versions/20260428T172000Z.pdf#page=16).
An isotropic pair can be completed to a symplectic basis by duality of
the pairing, adjusting a complementary generator to make the two
complements orthogonal. All the required local order-eight points
are rational by §1.

**First step.** On the product the fourth entry, with index 3, is zero
in $C(O)$. The other three are nonzero. The [gluing argument](GLUING.md)
gives the ratios $L_1/L_0,L_2/L_0$ and proves that the three divisions
and the choice of pivot are valid. To see why it recovers the actual
fourth coordinate, translate the source point by $R$ or $S$. Its image
in the dual chart undergoes the corresponding permutation. The three
visible entries are already proportional to the true entries by the
isogeny identity. The common pivot puts the two triples on the same
scale, so their union recovers the image, including the missing entry.
This works also when a single projected input is a point at infinity.

**Ordinary steps.** An indecomposable source in dimension two has
no zero even theta constant. In particular every entry of $C(O)$
is nonzero. This is a test on the source, so it still holds on the
step that returns to a product. The two vectors $C(U),C(V)$ have the
form

$$
 x=(uL_0,uL_1,vL_2,vL_3),\qquad
 y=(wL_0,zL_1,wL_2,zL_3).
$$

Here $u,v,w,z$ are all nonzero, as in Remark 7 of the paper.
For a direct check, if either two-entry block of the dual coordinates
of $g(U)$ vanished, a nontrivial diagonal sign translation in
$\ker\widehat g$ would fix the projective point. On an indecomposable
target the level-two map identifies points up to sign, so that
translation would be $2g(U)$, contrary to complementarity. On a split
target the dual kernel must be a graph by §2 since its quotient is
indecomposable. Every nonzero element then has both components
nonzero. Even allowing an independent sign on each factor, both
components would have to be negated, again forcing $2g(U)$. The
argument for $V$ is identical.

Thus `step8` can recover $L$ up to scale as

$$
 (1,x_1/x_0,y_2/y_0,x_1y_3/(x_0y_1)).
$$

Multiplying by $x_0y_0y_1$ gives the exact four products in the
routine. The square check follows from $C(O)=L^2$ projectively.
New generators come from the images of the old ones, so the next
order-eight pair doubles to the prescribed order-four pair. When
a split occurs, §5 below restarts the argument on the actual product.

**Last two steps.** With order four left we still have $R$ and $S$.
To see that the indicated roots exist in $k$, complete them locally
to compatible lifts over $k$. The same pairing correction as in §3
works without a product decomposition. For any prospective order-eight
lift $U$, $4U\ne0$. Perfectness of $e_2$ gives a two-torsion point
$Z$ with $e_8(U,Z)=e_2(4U,Z)=-1$. Add $Z$ to $V$ if necessary.
These lifts need only exist.
The compatible dual null ratios are rational, since the symmetric
level-two theta structure is fixed by a rational symplectic basis of
four-torsion. Equivalently at this step the order-eight ratios just
computed use only $k$-coordinates. Use this compatible choice
first. Its images supply the order-four pair specifying the last
source chart, and these particular lifts can again be extended to
order eight over $k$ to obtain a rational final dual null.

Normalize $L_0=1$. In the penultimate step the coordinates of $g(R)$
in the dual chart are the first permutation of $L$. Thus
$C(R)\sim(L_1,L_1,L_2L_3,L_2L_3)$. The code takes two square roots,
then sets $L_3=C(R)_2L_1/(C(R)_0L_2)$. Any changes of signs have the
form $(1,s,t,st)$. This is a character
$\chi_c(j)=(-1)^{c_1j_1+c_2j_2}$ on two-bit indices. After $H$ it
permutes the coordinates of the last source by exclusive-or with $c$.

To see the effect on the **final** step, write $X'$ for this permutation
of $X$. Then $C(X')_j=\chi_c(j)C(X)_j$. Put
$D_j=i^{c_1j_1+c_2j_2}$ with $i^2=-1$ in $k$. The products in
the isogeny identity change by $D_j^2$, so the last dual null and
point coordinates can be taken as $D_j L_j$ and $D_j Y_j$.
These are two ordinary phase changes. Any remaining choice of signs
with first sign one is a character times $(-1)^{b j_1 j_2}$,
$b\in\{0,1\}$. These are chart changes of the same type as in §5.
This gives rational roots even after the free penultimate signs, and
agrees with
[§4.2, equations 6–7 and the last-step analysis](https://opencryptology.org/2023/1747/versions/20260428T172000Z.pdf#page=21).
The same signs are used for the null and every evaluation. For a segment
starting at order four the gluing step already supplies compatible lifts,
so only the final step remains.

**Getting the right multiples.** After $j$ steps in a segment of initial
exponent $l$, a stack entry of order exponent $a$ represents the prefix
image of the original generators multiplied by $2^{l-j-a}$. Doubling
$m$ times decreases $a$ by $m$. Pushing an entry through the next
quotient increases $j$ by one and decreases $a$ by one. The invariant
is unchanged. Taking equal source points in the duplication formula
gives $\theta(2P)\cdot O\sim H(Y^2)=H(C(X)^2/C(O))$ with componentwise
products, squares and divisions. Thus the formula used by `qdouble` divides by
$O$ and $C(O)$ componentwise. Where $O$ has a zero, `image_double`
uses the original point multiplied by $2^{l-j-a+m}$ followed by the
same prefix. These agree because the prefix is a homomorphism.
The [stack check](../../tests/test_qfesta.py) examines every starting
exponent up to 390 and all its possible stopping prefixes.

## 5. Returning to a product

The ten even theta constants detect a product. Exactly one vanishes
on a product, and none vanishes on an indecomposable principally polarized
surface of dimension two. We use the level-(2,2) criterion and splitting
construction in [Dartois et al., pp. 17–20](https://opencryptology.org/2023/1747/versions/20260428T172000Z.pdf#page=17).

In code order the tests are six signed relations
$v_0v_k=\pm v_iv_j$ for $\{i,j,k\}=\{1,2,3\}$, and the four entries
of $C(v)$. For $z=H(v)$ one has
$z_0z_k+z_iz_j=2C(v)_k$ for $k=1,2,3$. Multiplying positions 1 and 3
by a square root of $-1$ first changes $C(v)_1$ to the old $C(v)_0$.
This accounts for every branch of `split_at`. The changes of chart
are the Fourier transform, a phase on a binary index, a permutation
of the three nonzero indices and, if necessary, a sign on slot 11.
The permutation is linear on the index plane over $\mathbb F_2$.
The last sign is the quadratic phase $(-1)^{ij}$ on binary indices
$(i,j)$. These operations normalize the theta translations. Indeed
conjugation exchanges shifts and characters under Fourier transform,
and the quotient of a quadratic phase and its translate is a character
times a constant. They carry the vanishing even constant to the usual
product relation, and act on all images as well as the null.

The resulting matrix has determinant zero and is nonzero. The product
theta structure is a Segre embedding of the two lines of unsigned
points. Any nonzero row and any nonzero column recover the two projective
factors. Hence `project_lines` works also when its usual corner is zero.
On a line with null $(a:b)$ the four branch points are

$$
 (a:b),\quad(a:-b),\quad(b:a),\quad(b:-a).
$$

They are distinct since the curve is smooth. Under
$X=(aV+bU)/(aV-bU)$, their images are respectively
$\infty,0,r/t,t/r$ with $r=a^2+b^2$ and $t=a^2-b^2$.
Distinctness excludes $abrt=0$ and repeated roots. The resulting
Montgomery coefficient is $-(r^2+t^2)/(rt)$. The two lines fixed by
$(U:V)\mapsto(U:-V)$ represent halves of the point sent to zero
and give $X=\pm1$. The change on the line is defined over $k$ since
it matches three rational branch points. On any monic Weierstrass
model it translates a root to zero and scales by $\pm1/z(C)$ for
one such half $C$. By §2 that scale is a square. Consequently the
new monic model has the right twist, and `read_point` can lift all
finite images over $k$.

**One sign for the whole factor.** Choose the first transported point
$X$ not fixed by negation. Its lift chooses one of the two signs for
the map on that factor. For each other such point $Y$, evaluate the
image of their source sum. Equality of the unsigned images of $X+Y$
and $X-Y$ would require $2Y=0$ or $2X=0$, including if one sum is
infinity. The sum therefore selects exactly one relative sign. A point
fixed by negation needs no choice. The result is one isomorphism per
factor for all remaining generators and both marks. A simultaneous
negation simply transports the next kernel by an isomorphism.

The exponent drops on every step. By §2 the output of the gluing
step itself is indecomposable. The very next step can already return
to a product, including when $l=2$. A segment stops at the first
product it encounters. By §1 and the terminal product argument, it
cannot pass the end without finding one. This proves the induction
for the whole chain, however often it returns to a product.

## 6. Which factor carries the mark?

A polarized **isomorphism** between elliptic products has degree sum one
in every row and column. Thus even with two isomorphic factors the
only freedom is a permutation and an isomorphism on each factor.
This identifies the factors from the abstract construction with the
ones actually returned by `quotient_bundle`.

Write $g_0$ for the primitive pairing of the starting basis. The two
[odd restrictions](CORRECTNESS.md#2-why-a-norm-gives-the-requested-degree)
give $g_0^r$ and $g_0^{-r}$ for $r=d$ or $D$. In decryption the
right-hand marked basis has pairing $g_0^{dT}$ after both ternary
walks. The two restriction degrees are $T$ and $N-T$, so the final
pairings are $g_0^{dT^2}$ and $g_0^{-dT^2}$. An odd degree preserves
a full basis. Opposite odd exponents differ modulo $N>2$.
The masks have determinant one. Negating both marks also has
determinant one. Thus exactly one factor passes `select_mark` in
each case, without using its position or its $j$-invariant.

**The last isomorphism.** Here is a verification of the small-norm
step in [recipient recovery](CORRECTNESS.md#3-why-the-recipient-sees-the-senders-point).
On the starting curve write $i$ for its automorphism with $i^2=-1$.
Any endomorphism $\xi$ of degree below $p/4$ commutes with $i$.
Indeed the differential of $\xi i-i\xi$ vanishes, so a nonzero
commutator would have inseparable degree at least $p$. The degree
parallelogram identity bounds its degree by $4\deg\xi<p$.
If $r,s$ are the integral traces of $\xi,i\xi$, respectively, then
$2\xi=[r]-[s]i$. Taking degrees gives $4\deg\xi=r^2+s^2$, forcing
both traces even. The degree is a sum of two integral squares.

If the stored intermediate curve had $j=1728$, both restrictions into
it would yield endomorphisms of degrees $d,N-d$ of the starting curve.
One is 3 modulo 4, impossible. If it had $j=0$, an automorphism
$\omega$ of order three gives $\widehat\mu\omega\mu$ of degree $d^2$
and trace $-d$ since $\omega+\widehat\omega=-1$. This too is impossible.
The setup inequalities ensure $4\max(N,d^2)<p$ in every row.
Only the overall sign remains. The selected first mark maps to
$\pm[T\beta]P_m$. Dividing its coefficient by the odd $T$ and taking
the smaller representative returns the unique $0<\beta<N/2$.

## What to review

The main interface with the published theorems is the signed
four-torsion basis in §3 and the compatible target convention in §4.
Check these against the indexed formulas in the paper. The
[elliptic oracle](../../tests/fixtures/qfesta/product_oracle.py)
checks whole pairs of marks against separately constructed elliptic
maps. The [walk and encoding argument](WALK.md) covers the steps
outside the binary quotient. The test coverage and this proposed
derivation are complementary evidence for an independent reviewer.

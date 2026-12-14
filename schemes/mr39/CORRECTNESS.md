# Why MR39 decodes

The [ten configurations](constructions/mr39-ladder-v1/specification.txt) change the size $m$ of the hidden binary matrices. Each exchange still produces a $39\times39$ array for the decoder. Even a change in almost every bit of that array can have low rank.

## Where the bound of 16 comes from

Use the notation in the specification. All arrays in this step are binary. Split the stacked, flattened matrices as $E=[E_0\mid E_1]$ and $F=[F_0\mid F_1]$. Alice knows $S=E_0$ and publishes $T=E_0A+E_1$ along with the seed for $A$. Bob sends $U=F_0+F_1A^\top$ and $V=G+F_1T^\top$, where $G$ is the encoded message. The two occurrences of $F_1 A^\top E_0^\top$ cancel in

$$W=V+US^\top=G+F_0E_0^\top+F_1E_1^\top=G+FE^\top.$$

The $(i,j)$ entry of the error takes the bitwise inner product of Bob's $C_iD$ with Alice's $BR_j$. Expanding over the two hidden indices gives

$$(FE^\top)_{ij}=\sum_{a,b=1}^4 (B^\top C_i)_{ab}(R_jD^\top)_{ab}.$$

Only the first factor depends on $i$ and only the second depends on $j$. Each of the 16 terms therefore contributes at most one to the rank. The same $B$ across Alice's matrices and the same $D$ across Bob's are essential to this argument. The bound holds at every matrix size, including the smallest.

## Why the interpolation always works within that bound

Read each row of $W$ as an element $y_i=f(g_i)+e_i$ of the 39-bit field. The evaluation points $g_i$ form a binary basis. The encoder uses $f(Z)=\sum_{j=0}^6 a_j Z^{2^j}$. A nonzero polynomial of this form with highest index $j$ has at most $2^j$ roots. It is binary-linear, so its kernel has dimension at most $j$. Two distinct codewords therefore differ by a map of rank at least $39-6=33$. A word at distance at most 16 has a unique decoding.

The [native decoder](../../implementations/mr39_gabidulin.c) finds a monic linearized polynomial $\Lambda$ of binary degree index 16 and a linearized $Q$ of index at most 22 with $Q(g_i)=\Lambda(y_i)$. These equations always have a solution. The span of the $e_i$ has dimension at most 16. Starting with $L(Z)=Z$, adjoin each independent error direction $u$ by replacing $L$ with $L^2+L(u)L$. This kills $u$ and the previous span, preserves monicity and raises the index by one. Square further if needed to reach 16. With this $\Lambda$, take $Q=\Lambda\circ f$.

Every solution of the equations works. The linear map $Q-\Lambda\circ f$ takes the basis into the span of the $\Lambda(e_i)$ and has rank at most 16. If nonzero, its index at most 22 would force rank at least 17. It vanishes identically. This also justifies setting the free variables in elimination to zero. In descending composition division the leading coefficient is raised to $2^{16}$. Raising it to $2^{23}$ inverts that step in this field. The recovered seven coefficients give the same 273 bits, including the low 256 used for the key.

## Why this profile uses 39

For a full-length square Gabidulin code over an $n$-bit field, correcting rank 16 requires dimension at most $n-32$. At 38 that leaves $38\cdot6=228$ payload bits. At 39 there are $39\cdot7=273$. Thus 39 is the first length in this family that fits the chosen 256-bit key directly. This calculation does not establish optimality among all codes or the hardness of any level.

## Finite sampling

After $i$ independent vectors have been chosen, their span contains $2^i$ of $2^m$ possible draws. With ideal independent bits, a step exhausts its $c_m$ tries with probability $2^{-c_m(m-i)}$ conditional on reaching it. There are at most 40 basis calls per side. A union bound gives

$$80\sum_{i=0}^3 2^{-c_m(m-i)} < 2^{-149}.$$

Each cap is minimal for this bound. Exhaustion stops the operation. Conditional on completed honest sampling and exact execution the decoder agrees. This calculation assumes successful external operations such as allocation and entropy delivery.

The [tests](../../tests/test_mr39.py) check the caps with rational arithmetic, force exhaustion in the native sampler, check the revision 4 transcript, verify the field modulus, and generate independent received words at every rank from 0 through 16. They exercise the implementation separately from the algebraic argument.

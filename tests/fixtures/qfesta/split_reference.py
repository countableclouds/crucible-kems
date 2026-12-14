"""Research prototype for honest, synthetic QFESTA split-chain arithmetic.

Use only inside a disposable Sage 10.1 process after importing fixed_setup.
The input and output are two kernel generators and the two marked points
(with their sum). Use this diagnostic for mathematical checks only.
No participant files are modified. No automatic retries, reseeding or resampling.
"""
from collections import Counter
from sage.all import ZZ
from theta_structures.couple_point import CouplePoint as Pair
from theta_structures.split_structure import SplitThetaStructure
from theta_isogenies.isomorphism import SplittingIsomorphism
from theta_isogenies.gluing_isogeny import GluingThetaIsogeny as BaseGlue
from theta_isogenies.isogeny import ThetaIsogeny
from theta_isogenies.isogeny_sqrt import ThetaIsogeny4, ThetaIsogeny2
from elliptic_curve import WeierstrassToMontgomery
from theta_structures.dimension_two import ThetaPoint
import d2isogeny
if not __debug__:
    raise RuntimeError("The reference requires assertions.")
counts = Counter()

class GluingThetaIsogeny(BaseGlue):
    """Use the other kernel lift if the first two overlapping coordinates vanish."""
    def __init__(self,U,V):
        super().__init__(U,V)
        self.shifts = {1: U.double(),2: V.double()}
    def __call__(self,X):
        def partial(T):
            a = ThetaPoint.to_squared_theta(*self.base_change(T))
            return [b*c for b,c in zip(self._precomputation,a)]
        v = partial(X)
        h = self._zero_idx
        assert h in range(4) and not v[h]
        if not any(v):
            counts['singleton'] += 1
            v[h] = self.codomain().base_ring().one()
        else:
            # A lift translates indices by XOR. Use the same, nonzero
            # projective coordinate on each side to determine the scale.
            step = 1 if v[h^2] or v[h^3] else 2
            if step == 2:
                counts['other_shift'] += 1
            i = next(i for i in range(4) if i^step != h and v[i])
            w = partial(X+self.shifts[step])
            assert w[i^step]
            v[h] = w[h^step] * v[i] / w[i^step]
        return self.codomain()(ThetaPoint.to_hadamard(*v))

class Chart(SplitThetaStructure):
    """Read a nonzero row and column of the Segre point, even when b vanishes."""
    @staticmethod
    def split(point):
        a,b,c,d = point.coords()
        assert (a or b or c or d) and a*d == b*c
        return ((a,b) if a or b else (c,d)), ((b,d) if b or d else (a,c))

def split_data(domain):
    check = SplittingIsomorphism.__new__(SplittingIsomorphism)
    try:
        loc = check.identify_even_index(domain.coords())
    except ValueError as why:
        if str(why) != 'Not a product of elliptic curves':
            raise
        return None
    conversion = SplittingIsomorphism(domain)
    split = Chart(conversion.codomain())
    return tuple(loc), lambda T: split(conversion(T))

def compatible_images(images, single):
    """Recover one consistent sign per factor using a pivot of order > 2."""
    out = [single(X) for X in images]
    sums = {}
    for j in range(2):
        pivot = next((idx for idx,X in enumerate(out) if X[j] != -X[j]), None)
        if pivot is None:
            continue
        P = out[pivot][j]
        for i, X in enumerate(out):
            if i == pivot or X[j] == -X[j]:
                continue
            key = tuple(sorted((pivot,i)))
            if key not in sums:
                sums[key] = single(images[pivot]+images[i])
            val = sums[key][j]
            plus = (P + X[j] in (val,-val))
            minus = (P - X[j] in (val,-val))
            assert plus != minus
            if minus:
                X[j] = -X[j]
    return out

def product_map(kernel, e):
    """Test both elementary product cases at the next two-torsion subgroup."""
    D = ZZ(2)**(e-1)
    U,V = [D*X for X in kernel]
    left,right = U.curves()
    assert U != V and all(not (X[0].is_zero() and X[1].is_zero()) for X in (U,V))
    assert all((2*T).is_zero() for X in (U,V) for T in X.points())
    rank = [len({X[j] for X in (U,V,U+V) if not X[j].is_zero()}) for j in (0,1)]
    assert rank in ([1,1],[3,3])
    if rank[0] == 1:
        counts['separate'] += 1
        pair = [next(X[j] for X in (U,V) if not X[j].is_zero()) for j in (0,1)]
        a,b = left.isogeny(pair[0]),right.isogeny(pair[1])
        return lambda X: Pair(a(X[0]), b(X[1]))
    if left.j_invariant() == right.j_invariant():
        for f in right.isomorphisms(left):
            if f(U[1]) == U[0] and f(V[1]) == V[0]:
                counts['graph'] += 1
                def quotient(X):
                    Y = f(X[1])
                    return Pair(X[0]-Y,X[0]+Y)
                return quotient
    return None

def montgomery(records, e, force=False):
    assert e >= 2
    maps = []
    for j, E in enumerate(records[0].curves()):
        if not force and (E.a1(),E.a3(),E.a4(),E.a6()) == (0,0,1,0):
            maps.append([X[j] for X in records])
            continue
        order4 = ZZ(2)**(e-2)*records[0][j]
        assert (4*order4).is_zero() and not (2*order4).is_zero()
        _, pts = WeierstrassToMontgomery(E, order4.xy()[0], [X[j] for X in records])
        maps.append(pts)
    return [Pair(x,y) for x,y in zip(*maps)]


def lift_four(pair):
    """Four-torsion: choose compatible halves in rational eight-torsion."""
    # For an order-four point on a maximal curve with 8 dividing p+1,
    # each of its four halves lies over the base. A different lift of
    # the second generator by a two-torsion point flips the last pairing bit.
    def halves(T):
        H = T.division_points(2)
        assert len(H) == 4 and all(2*V == T for V in H)
        return sorted(H,key=lambda point:tuple(int(y) for x in point for y in x.list()))
    U,V = pair
    L = Pair(halves(U[0])[0],halves(U[1])[0])
    R = Pair(halves(V[0])[0],halves(V[1])[0])
    v = L[0].weil_pairing(R[0],8)*L[1].weil_pairing(R[1],8)
    assert v == 1 or v == -1
    if v != 1:
        R[0] += 2*V[0]
    assert 2*L == U and 2*R == V
    assert L[0].weil_pairing(R[0],8)*L[1].weil_pairing(R[1],8) == 1
    return L,R

def final_two(data):
    glue = GluingThetaIsogeny(*lift_four(data[:2]))
    assert not split_data(glue.codomain())
    final = ThetaIsogeny2(glue.codomain(),hadamard=(False,False))
    _,lift = split_data(final.codomain())
    counts['last_pair'] += 1
    counts['theta_steps'] += 2
    return 0,compatible_images(data[2:],lambda X:lift(final(glue(X))))

def segment(data, e):
    """Stop at the first product. Keep the generator preimages available."""
    assert e >= 3
    maps = []
    # A balanced tree supplies 8-torsion for each ordinary step.
    stack = [(e, data[:2])]
    while stack[0][0] >= 3:
        m, pair = stack[-1]
        if m > 3:
            delta = (m-2)//2
            if maps and not all(maps[-1].codomain().coords()):
                # Doubling in this coordinate system divides by the null
                # coordinates. The points we need already have preimages on
                # the initial product. Double there, then apply the same
                # quotient maps. Homomorphisms commute with doubling.
                original_shift = e - len(maps) - m + delta
                assert 0 < original_shift < e
                points = [X.double_iter(original_shift) for X in data[:2]]
                for g in maps:
                    points = [g(X) for X in points]
                counts['product_doubling'] += 1
            else:
                points = [X.double_iter(delta) for X in pair]
            stack.append((m-delta,points))
            continue
        assert m == 3
        step = (ThetaIsogeny(maps[-1].codomain(), *pair) if maps
                else GluingThetaIsogeny(*pair))
        maps.append(step)
        sp = split_data(step.codomain())
        if sp:
            break
        if len(stack) > 1:
            stack.pop()
        stack = [(r-1,[step(X) for X in prev]) for r,prev in stack]
    else:
        assert len(stack) == 1 and len(maps) == e-2
        step = ThetaIsogeny4(maps[-1].codomain(),*stack[0][1],hadamard=(False,False))
        maps.append(step)
        sp = split_data(step.codomain())
        if sp is None:
            step = ThetaIsogeny2(step.codomain(),hadamard=(True,False))
            maps.append(step)
            sp = split_data(step.codomain())
    assert sp is not None
    loc, lift = sp
    def evaluate(X):
        for g in maps:
            X = g(X)
        return lift(X)
    remaining = e-len(maps)
    counts['segments'] += 1
    counts['theta_steps'] += len(maps)
    if remaining:
        counts['split_with_'+str(remaining)+'_left'] += 1
    if remaining == 0:
        R,S = data[2:]
        P,Q = compatible_images([R,S],evaluate)
        return 0,[P,Q]
    return remaining,compatible_images(data, evaluate)

def image(E1,E2,P1,Q1,P2,Q2,e,points,strategy,use_theta=False):
    assert use_theta and 1 <= e <= 390
    data = [Pair(P1,P2),Pair(Q1,Q2),Pair(*points[0]),Pair(*points[1])]
    assert len(points)==3 and data[2]+data[3] == Pair(*points[2])
    assert data[0].curves() == (E1,E2)
    # Retain the initial Montgomery conversion used on the j=1728 pair.
    special = E1.j_invariant()==E2.j_invariant()==1728
    while e:
        # Keep the original choice of orientation on the initial standard
        # j=1728 pair. This makes reproducibility stronger than agreement up
        # to isomorphism. The general path also supports other curve models.
        if special and e > 1 and all(C.a_invariants()==(0,0,0,1,0) for C in data[0].curves()):
            A,B=data[:2]
            initial = d2isogeny.FromSpecialProdToProd(A[0],B[0],A[1],B[1],e)
            if initial:
                counts["standard_product"] += 1
                data = [Pair(*initial[-1](X)) for X in data]
                e -= 1
                continue
        direct = product_map(data[:2],e)
        if direct:
            data = [direct(X) for X in data]
            e -= 1
            if not e:
                assert all(Y.is_zero() for X in data[:2] for Y in X.points())
                return [data[2],data[3],data[2]+data[3]]
            continue
        assert e >= 2, 'final target must be a product'
        data = montgomery(data,e,force=special)
        special = False
        e,data = final_two(data) if e == 2 else segment(data,int(e))
    return [data[0],data[1],data[0]+data[1]]

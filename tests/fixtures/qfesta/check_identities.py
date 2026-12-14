"""Exact identities for honest QFESTA paths. Run with sage -python.

All identities are over polynomial rings or their fraction fields.
Nonzero denominators and the geometric hypotheses are addressed in the
QUOTIENT, GLUING and WALK notes. No sampled or native values are used.
"""
from sage.all import PolynomialRing, QQ, QuadraticField, matrix, identity_matrix

if not __debug__:
    raise SystemExit("Assertions required")


def radical():
    ring = PolynomialRing(QQ, names="a,b,x,w,z")
    a, b, x, w, z = ring.gens()
    # Degree three and the change to the next Tate model.
    u = x+a*b/x+b**2/x**2
    def cubic(t, b):
        return 4*t**3+a**2*t**2-18*a*b*t-4*a**3*b-27*b**2
    assert u.derivative(x)**2 * (4*x**3+(a*x+b)**2) == cubic(u, b)
    b = -w**3
    delta = a*w-3*w**2
    A, B = a-6*w, 9*b-a*delta
    assert cubic(z, b) == 4*(z+delta)**3 + (A*(z+delta)+B)**2
    assert B == -w*(a**2-3*a*w+9*w*w)
    assert A**3-27*B == (a+3*w)**3
    assert a**3-27*b == (a+3*w)*(a**2-3*a*w+9*w*w)
    # Difference of translations for two distinct roots w,z.
    assert delta-(a*z-3*z*z) == (w-z)*(a-3*(w+z))
    print("Tate quotient and three translations verified")


def elliptic():
    ring = PolynomialRing(QQ, names="a,b,c,x,r,s,t")
    a, b, c, x, r, s, t = ring.gens()
    f = x*(x*x+a*x+b)
    image = x+a+b/x
    assert image.derivative(x)**2*f == image*(image**2-2*a*image+a*a-4*b)
    assert f.derivative(x)**2 - 4*f*(a+2*x) == (x*x-b)**2
    general = f+c
    assert (general.derivative(x)**2-4*general*(a+2*x) ==
            (x*x-b)**2 - 4*c*(2*x+a))
    # After translating x(P) to zero, the line through -P is tangent
    # at the proposed half. Its other intersection is precisely -P.
    h = r*s + s*t + t*r
    assert ((x+r*r)*(x+s*s)*(x+t*t) - (r*s*t-x*(r+s+t))**2 ==
            x*(x-h)**2)
    # The affine change carrying a branch root to zero has the claimed
    # coefficient and square scale when its half goes to one.
    delta = r+3*s
    scale = 1/t
    assert scale**3*(x**3+delta*x*x+t*t*x) == (scale*x)**3+delta*scale*(scale*x)**2+scale*x
    print("Two-isogeny, doubling, halving and normalization verified")


def walsh():
    base = QuadraticField(-1, "ii")
    ring = PolynomialRing(base, names="a,b,c,d,u,v,w,z")
    a, b, c, d, u, v, w, z = ring.gens()
    def H(t):
        a,b,c,d = t
        return (a+b+c+d, a-b+c-d, a+b-c-d, a-b-c+d)
    def C(t):
        return H([x*x for x in t])
    p = (a,b,c,d)
    assert H(H(p)) == tuple(4*x for x in p)
    assert C((a*c+b*d,a*d+b*c,a*c-b*d,a*d-b*c)) == (
        2*(a*a+b*b)*(c*c+d*d), 2*(a*a-b*b)*(c*c-d*d), 8*a*b*c*d, 0)
    for phase in (1, base.gen()):
        X = a, phase*b, c, phase*d
        h = H(X)
        for i,j,k in [(2,3,1),(1,3,2),(1,2,3)]:
            assert h[0]*h[k]+h[i]*h[j] == 2*C(p)[k ^ int(phase != 1)]
    for j in (0,1,2,3):
        signs = tuple((-1)**bin(i & j).count("1") for i in range(4))
        assert H([v*s for v,s in zip(p,signs)]) == tuple(H(p)[i ^ j] for i in range(4))
        permuted = [p[i ^ j] for i in range(4)]
        phase = [base.gen()**bin(i & j).count("1") for i in range(4)]
        assert C(permuted) == tuple(v*t*t for v, t in zip(C(p), phase))
        assert signs[3] == signs[1]*signs[2]
    # Ordinary codomain reconstruction. No inversions or gauge choices.
    x = (u*a,u*b,v*c,v*d)
    y = (w*a,z*b,w*c,z*d)
    L = (x[0]*y[0]*y[1], x[1]*y[0]*y[1], x[0]*y[1]*y[2], x[1]*y[0]*y[3])
    assert L == tuple(u*w*z*a*b*e for e in p)
    # Origin and branches of the splitting chart.
    def X(v, w):
        return (a*w+b*v)/(a*w-b*v)
    r, t = a*a+b*b, a*a-b*b
    assert X(a,-b) == 0 and X(b,a) == r/t and X(b,-a) == t/r
    assert (c-r/t)*(c-t/r) == c*c-((r*r+t*t)/(r*t))*c+1
    print("Hadamard identities, product tests, signs and chart verified")


def complement():
    # Use the two ordered pairs (R0,S0), (R1,S1), with pairings
    # opposite in Z/4. W1, W2, R, S are rows, in that order.
    pairing = matrix([[0,1,0,0],[-1,0,0,0],[0,0,0,-1],[0,0,1,0]])
    basis = matrix([[2,0,2,1],[1,2,0,2],[1,0,1,0],[0,1,0,1]])
    target = matrix([[0,0,1,0],[0,0,0,1],[-1,0,0,0],[0,-1,0,0]])
    assert all(v % 4 == 0 for v in (basis*pairing*basis.transpose()-target).list())
    assert basis.det() % 2
    # Two-torsion translation operators up to a scalar. The normalization
    # squared is the derivative at the chosen root.
    ring = PolynomialRing(QQ, names="d,b,c")
    d,b,c = ring.gens()
    def M(d,b,c):
        diff = (d-b)*(d-c)
        R = matrix(ring, [[-d,-1],[d*d-diff,d]])
        assert R**2 == diff*identity_matrix(ring, 2)
        return R
    A, B = M(d,b,c), M(b,d,c)
    assert (A*B+B*A).is_zero()
    print("Order-four symplectic completion and involutions verified")


if __name__ == "__main__":
    radical()
    elliptic()
    walsh()
    complement()

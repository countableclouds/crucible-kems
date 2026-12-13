"""Generate or check the public challenge setup, without the research runtime.

Run with sage -python (10.1). The 128 anchor is the fixed public setup
submitted by countableclouds, r10. Every other basis comes from SHAKE256.
There is no search for a key or for a favorable instance.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
from sage.all import ZZ, GF, EllipticCurve, PolynomialRing, matrix, identity_matrix

if not __debug__:
    raise SystemExit("Assertions required")
HERE = Path(__file__).resolve().parent
SCALES = [*range(10, 18), *range(18, 33, 2), *range(36, 65, 4), *range(72, 129, 8)]


def parameters(t):
    e, b = 3*(t+2), 1
    while 3**b < 2**t:
        b += 1
    x, y = 2**(t+2), 3**b
    d, D = x-y, x*x+x*y+y*y
    N = 2**e
    assert d*D + y**3 == N and d >= 2**t and D >= 4**t
    for f in range(1, 65536, 2):
        p = 3*f*N-1
        if f % 3 and ZZ(p).is_prime(proof=True):
            break
    else:
        raise ValueError("No prime")
    assert min(d*(N-d), D*(N-D)) > p and p > 4*N and N*N > 4*p
    return p, f, e, b, d, D


def fields(p):
    F = GF(p*p, name="i", modulus=[1,0,1])
    R = PolynomialRing(GF(p), name="T")
    for u in range(1, 4096):
        if pow(u*u+1,(p-1)//2,p) != 1:
            break
    T = R.gen()
    g = (T*T-u)**2+1
    assert g.is_irreducible()
    L = GF(p**4, name="w", modulus=g)
    root = L.gen()**2-u
    assert root**2 == -1
    return F, L, root


def encode(c):
    h = c.polynomial()
    return [str(h[0]), str(h[1])]


def low_root(x):
    t = x.sqrt()
    return min((t,-t), key=lambda r: tuple(map(int,encode(r))))


def candidates(index, E, N, f):
    F = E.base_ring()
    p = int(F.characteristic())
    w = (p.bit_length()+7)//8
    for num in range(65536):
        raw = hashlib.shake_256(b"Crucible/QFESTA/setup/1"+bytes([index])+num.to_bytes(2,'big')).digest(2*w+32)
        a,b = (int.from_bytes(k, 'big') % p for k in (raw[:w+16],raw[w+16:]))
        x = F(a)+b*F.gen()
        r = x**3 + x
        if r.is_square():
            P = (3*f)*E(x,low_root(r))
            if (N//2)*P:
                yield P


def lift_action(P, L, root):
    """Evaluate (i, (i+pi)/2, (1+i*pi)/2) using a genuine half over F_(p^4)."""
    p = int(L.characteristic())
    E = EllipticCurve(L, [1,0])
    base = P.curve()
    F = base.base_field()
    def up(c):
        a,b = map(int,encode(c))
        return L(a)+b*root
    def down(c):
        a, b = (c+c**p)/2, (c-c**p)/(2*root)
        assert a == a**p and b == b**p
        return F(int(a.polynomial()[0]))+F.gen()*int(b.polynomial()[0])
    def i(V):
        return E(-V[0],root*V[1],V[2])
    def pi(V):
        return E([v**p for v in V])
    T = E(*[up(v) for v in P.xy()])
    x,y = T.xy()
    a,b,c = (x.sqrt(), (x-root).sqrt(), (x+root).sqrt())
    if a*b*c != -y:
        c = -c
    s = a*b+b*c+c*a
    H = E(x+s,-y-(a+b+c)*s)
    assert H+H == T
    return [base([down(v) for v in U]) for U in (i(T), i(H)+pi(H), H+i(pi(H)))]


def coordinates(P, Q, N):
    # The Weil pairing is on the public setup only.
    e = int(N).bit_length()-1
    z = P.weil_pairing(Q,N)
    assert z**(N//2) == -1
    def digit(w,g,k):
        if k == 1:
            assert w in (1,-1)
            return int(w == -1)
        l = k//2
        a = digit(w**(1<<(k-l)), g**(1<<(k-l)), l)
        return a+(digit(w/g**a,g**(1<<l),k-l)<<l)
    def coef(A):
        a = digit(A.weil_pairing(Q,N),z,e)
        b = digit(P.weil_pairing(A,N),z,e)
        assert a*P+b*Q == A
        return a,b
    return coef


def screen(actions, N, d, D, b, t):
    I, H, L = actions
    J = 2*H-I
    K = 2*L-identity_matrix(ZZ,2)
    M = matrix(ZZ,[[J[1,0],K[1,0]],[J[0,1],K[0,1]]])
    # U M V is diagonal. Pull the two modular kernels back through V.
    S,U,V = M.smith_form()
    assert U.det() in (-1,1) and V.det() in (-1,1) and U*M*V == S
    B = V*matrix.diagonal(ZZ,[N//math.gcd(int(S[i,i]),N) for i in range(2)])
    u,v = B.columns()
    while True:
        if u*u > v*v:
            u,v = v,u
        if 2*abs(u*v) <= u*u:
            break
        v -= ((2*(u*v)+u*u)//(2*(u*u)))*u
    assert all(k%N == 0 for k in M*u)
    return int(u*u) if (u*u)*min(d*b,D)**2 >= N**2*2**t else 0


def setup(t, anchor):
    p,f,e,b,d,D = parameters(t)
    N = 1<<e
    F,L,root = fields(p)
    E = EllipticCurve(F,[1,0])
    def field(pair):
        a,z = map(int,pair)
        assert 0 <= a < p and 0 <= z < p
        return F(a)+F.gen()*z
    def pairs():
        if t == 128:
            assert int(anchor["p"]) == p
            yield [E(*map(field,P)) for P in anchor["basis"]]
        else:
            points = candidates(t,E,N,f)
            for P in points:
                for Q in points:
                    if (N//2)*P != (N//2)*Q:
                        yield P,Q
                        break
    for attempt,(P,Q) in enumerate(pairs()):
        coord = coordinates(P,Q,N)
        assert not N*P and not N*Q
        matrices = [matrix(ZZ,[coord(u),coord(v)]).transpose() for u,v in
                    zip(lift_action(P,L,root),lift_action(Q,L,root))]
        shortest = screen(matrices,N,d,D,b,t)
        if shortest:
            break
    else:
        raise ValueError("No admissible basis")
    zeta = field(anchor["zeta3"]) if t == 128 else (low_root(F(-3))-1)/2
    assert zeta**2+zeta+1 == 0
    result = dict(scale=t,p=str(p),f=f,a=e,b1=b,b2=2*b,D1=str(d),D2=str(D),
                  zeta3=encode(zeta),basis=[[encode(c) for c in U.xy()] for U in (P,Q)],
                  actions=[[[str(x) for x in row] for row in M] for M in matrices],
                  pair_index=attempt,lattice_min_squared=str(shortest))
    if t == 128:
        for k,v in result.items():
            if k in anchor:
                assert anchor[k] == v, k
    return result


if __name__ == "__main__":
    anchor_path = HERE/"anchor.json"
    assert hashlib.sha256(anchor_path.read_bytes()).hexdigest() == "6c8f6e5a2a4881a6ccd2d0e1a1477c0107f8c8178477982c2d231dfd0e3ea258"
    anchor = json.loads(anchor_path.read_text())
    out = []
    for t in SCALES:
        if len(sys.argv) > 1 and sys.argv[1].isdigit() and t != int(sys.argv[1]):
            continue
        data = setup(t,anchor)
        out.append(data)
        print("QFESTA", t, "OK", data["pair_index"], flush=True)
    path = HERE/"settings.json"
    text = json.dumps(out,indent=2)+"\n"
    if sys.argv[1:] == ["--generate"]:
        path.write_text(text)
    elif len(out) == len(SCALES):
        assert path.read_text() == text

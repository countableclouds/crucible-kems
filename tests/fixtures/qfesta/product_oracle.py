"""Independent elliptic oracle for the product-aware quotient.

Run with sage -python product_oracle.py ./product_driver. Build the tiny
test driver against the same C headers as the adapter. No challenge inputs.
"""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from sage.all import GF, EllipticCurve, set_random_seed, ZZ
import sage.version

if not __debug__:
    raise SystemExit("Assertions required")
root = Path(__file__).resolve().parents[3]
data = root/"schemes/qfesta-kem/constructions/qfesta-split-v1/setup/settings.json"
settings = {i["scale"]: i for i in json.loads(data.read_text())}
set_random_seed(202612131)
events = Counter()
nchecks = 0


def add(X,Y):
    return tuple(x+y for x,y in zip(X,Y))


def times(m,X):
    return tuple(m*x for x in X)


def order_point(C,n,prime):
    for _ in range(256):
        P = ((p+1)//n)*C.random_point()
        if (n//prime)*P:
            assert not n*P
            return P
    raise ValueError("point sample")


def basis(C,n):
    a = order_point(C,n,2)
    for _ in range(256):
        b = order_point(C,n,2)
        if (n//2)*b != (n//2)*a:
            return a,b
    raise ValueError("basis")


def montgomery(C):
    P = order_point(C,4,2)
    r = (2*P)[0]
    A = (C.a2()+C.a1()**2/4+3*r)/(P[0]-r)
    M = EllipticCurve(F,[0,A,0,1,0])
    return M,C.isomorphisms(M)[0]


def send(run,scale,n,domain,K,marks):
    def field(q):
        h = q.polynomial()
        return "".join(format(int(h[i]),'0%dx'%width) for i in (0,1))
    def point(P):
        if not P:
            return "1"
        return "0 "+field(P[0])+" "+field(P[1])
    charts = [montgomery(C) for C in domain]
    items = [str(scale),str(n)]+[field(c.a2()) for c,_ in charts]
    for X in K+marks:
        items.extend(point(h(T)) for (_,h),T in zip(charts,X))
    run.stdin.write(" ".join(items)+"\n")
    run.stdin.flush()
    raw = run.stdout.readline()
    if not raw:
        raise RuntimeError(("product driver stopped",run.poll(),scale,n))
    it = iter(raw.split())
    counts = {k:int(next(it)) for k in
              ("glue","interior","graph","separate","lastpair","shifted","singleton","redirect")}
    events.update(counts)
    def read():
        u = next(it)
        return F(int(u[:width],16))+F.gen()*int(u[width:],16)
    curves = [EllipticCurve(F,[0,read(),0,1,0]) for _ in range(2)]
    def result(C):
        return C(0) if int(next(it)) else C(read(),read())
    out = [tuple(result(C) for C in curves) for _ in range(2)]
    assert next(it,None) is None
    return out,counts


def agree(val,ref):
    for perm in ((0,1),(1,0)):
        if all(any(all(h(x[j])==y[k] for x,y in zip(val,ref))
                   for h in val[0][j].curve().isomorphisms(ref[0][k].curve()))
               for j,k in enumerate(perm)):
            return True
    return False


def test_case(run,scale,d,schedule,head,tail,*,mixed=False):
    global nchecks
    n = sum(schedule)+head+tail
    N = 1<<n
    E = EllipticCurve(F,[0,1])
    rho = (F(-3).sqrt()-1)/2
    def turn(P,k):
        return E(P[0]*rho**(k%3),P[1],P[2])
    for _ in range(128):
        T = order_point(E,d,d)
        if turn(T,1) not in [i*T for i in range(d)]:
            break
    phi = E.isogeny(T)
    D,psi = phi.codomain(),phi.dual()
    assert E.j_invariant()!=D.j_invariant()
    def separate(use):
        if not use:
            return (E,D),lambda X:X,lambda X:X
        a,b = (C.isogeny(order_point(C,2,2)) for C in (E,D))
        u,v = a.dual(),b.dual()
        return ((a.codomain(),b.codomain()),lambda X:(a(X[0]),b(X[1])),
                lambda Y:(u(Y[0]),v(Y[1])))
    def block(X,idx,sign):
        P,Q=X
        m=ZZ(2**schedule[idx]-d).sqrt()
        assert m in ZZ and m%2
        return (m*P-sign*turn(psi(Q),-idx),m*Q+sign*phi(turn(P,idx)))
    for _ in range(48):
        left,adj0,f0=separate(head)
        right,f1,adj1=separate(tail)
        def forward(X):
            X=f0(X)
            for k in range(len(schedule)):
                X=block(X,k,1)
            return f1(X)
        def backward(Y):
            Y=adj1(Y)
            for k in reversed(range(len(schedule))):
                Y=block(Y,k,-1)
            return adj0(Y)
        K,seen=[],[]
        seeds=[(P,right[1](0)) for P in basis(right[0],N)]
        if head or tail:
            seeds += [(right[0](0),P) for P in basis(right[1],N)]
        for seed in seeds:
            X=backward(seed)
            H=times(N//2,X)
            if any(H) and H not in seen:
                K.append(X)
                seen.append(H)
            if len(K)==2:
                break
        if len(K)==2:
            break
    assert len(K)==2
    assert all(not any(forward(X)) for X in K)
    P,Q=basis(left[0],N)
    R,S=basis(left[1],N)
    a,b=K
    O,Z=left[0](0),left[1](0)
    if mixed:
        # In each factor the two projected kernel generators give a
        # basis on E[2]. Use all four halves of each of two prescribed
        # doubles. The ordinary shift has no common pivot for these marks.
        assert not head and not tail and n >= 2
        a4, b4 = times(N//4, a), times(N//4, b)
        def halves(i, diagonal):
            x, y = a4[i], b4[i]
            assert 2*x and 2*y and 2*x != 2*y
            base = x + y if diagonal else y
            values = [base, base+2*x, base+2*y, base+2*x+2*y]
            assert all(2*z == 2*base for z in values)
            return values
        mixed_marks = [(l,r) for direction in (False, True)
                       for l in halves(0, direction) for r in halves(1, not direction)]
        assert len(set(mixed_marks)) == 32
        # Include both orientations at the full 390-step length. Retain
        # the second mark to check relative signs as well as both curves.
        for mark in mixed_marks if n < 100 else mixed_marks[::16]:
            marks = [mark, (P,Z)]
            expected = [forward(X) for X in marks]
            # Neither sign can be checked on a point fixed by negation.
            assert all(2*T for Y in expected for T in Y)
            assert all(backward(Y)==times(N,X) for X,Y in zip(marks,expected))
            actual, stats = send(run,scale,n,left,K,marks)
            assert agree(actual,expected), (scale,d,n,schedule,stats)
            assert stats["shifted"] > 0 and stats["singleton"] == 0, stats
            if len(schedule)>1:
                assert stats["interior"] >= 1
            nchecks += 1
        print("MIXED",scale,d,n,nchecks,flush=True)
        return
    patterns=[[(P,R),(Q,2*S)],[(P,Z),(Q,Z)],[(O,R),(O,S)],
              [(P+Q,(N//2)*R),(O,S)],[(O,Z),((N//2)*P,(N//2)*R)]]
    for j,marks in enumerate(patterns if n<100 else patterns[:1]):
        kernel = [add(b,times(2,a)),add(a,b)] if j%2 else K
        expected = [forward(X) for X in marks]
        assert all(backward(Y)==times(N,X) for X,Y in zip(marks,expected))
        actual,stats=send(run,scale,n,left,kernel,marks)
        assert agree(actual,expected),(scale,d,n,head,tail,schedule,j,stats)
        if len(schedule)>1:
            assert stats["interior"]>=1
        nchecks+=1
    print("OK",scale,d,n,head,tail,nchecks,flush=True)


def check_graph(run, scale, curve, steps):
    """Quotients between isomorphic factors, with separately known maps."""
    global nchecks
    # On y² = x³ + 1, cycling the roots by a cube root of unity gives
    # successive graphs transverse to the previous dual kernel. The
    # 1728 and generic curves below need only a single graph step.
    C = curve
    O = C(0)
    N = 1 << steps
    rot = (F(-3).sqrt() - 1) / 2
    def turn(P, sign):
        if steps == 1 or not P:
            return P
        return C(P[0] * rot**sign, P[1])
    def forward(X):
        a, b = X
        for _ in range(steps):
            c = turn(b, 1)
            a, b = a-c, a+c
        return a, b
    def adjoint(Y):
        a, b = Y
        for _ in range(steps):
            a, b = a+b, turn(b-a, -1)
        return a, b
    K = [adjoint((P, O)) for P in basis(C, N)]
    assert all(not any(forward(x)) for x in K)
    doubles = [times(N//2, x) for x in K]
    assert all(all(x) for x in doubles) and doubles[0] != doubles[1]
    # Use both input factors so opposite signs or different isomorphisms
    # on the two marked points cannot pass merely by permuting the factors.
    order = max(16, N)
    P, Q = basis(C, order)
    marks = [(P, O), (O, Q)]
    expected = [forward(x) for x in marks]
    assert all(2*T for y in expected for T in y)
    assert all(adjoint(y) == times(N, x) for x, y in zip(marks, expected))
    actual, stats = send(run, scale, steps, (C, C), K, marks)
    assert stats["graph"] == steps and not stats["glue"]
    assert agree(actual, expected), (scale, steps, stats)
    nchecks += 1
    print("GRAPH", scale, steps, nchecks, flush=True)


with subprocess.Popen([sys.argv[1]],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as run:
    for index,d,plans in ((10,3,[(2,),(2,)*2,(2,)*3,(2,)*6,(2,)*15]),
                          (15,7,[(3,),(4,),(5,),(3,4),(5,4,3),(5,3,4)*3]),
                          (128,3,[(2,)*195,(2,)*194])):
        p=int(settings[index]["p"])
        width=2*((p.bit_length()+7)//8)
        F=GF(p*p,name="i",modulus=[1,0,1])
        for plan in plans:
            sides=[(0,0),(1,0),(0,1),(1,1)]
            if index==128:
                sides=[(0,0)] if len(plan)==195 else [(1,1)]
            for head,tail in sides:
                test_case(run,index,d,plan,head,tail)
    assert nchecks == 222 and events["lastpair"] and events["interior"] and events["separate"]
    base_events = events.copy()
    set_random_seed(202612133)
    for index, d, plan in [(10,3,(2,)),(10,3,(2,2)),(15,7,(3,)),(15,7,(4,)),
                           (15,7,(5,)),(128,3,(2,)*195)]:
        p = int(settings[index]["p"])
        width = 2*((p.bit_length()+7)//8)
        F = GF(p*p,name="i",modulus=[1,0,1])
        test_case(run,index,d,plan,0,0,mixed=True)
    mixed_events = events.copy()
    set_random_seed(202612134)
    for index, lengths in [(10, (1, 2, 3, 6, 12, 36)), (128, (390,))]:
        p = int(settings[index]["p"])
        width = 2*((p.bit_length()+7)//8)
        F = GF(p*p, name="i", modulus=[1, 0, 1])
        if index == 10:
            E = EllipticCurve(F, [1, 0])
            check_graph(run, index, E, 1)
            other = E.isogeny(order_point(E, 3, 3)).codomain()
            assert other.j_invariant() not in (0, 1728)
            check_graph(run, index, other, 1)
        for n in lengths:
            check_graph(run, index, EllipticCurve(F, [0, 1]), n)
    run.stdin.close()
    assert run.wait()==0
assert nchecks == 222+5*32+2+9 and events['graph'] == 452
assert not events["singleton"] and events["shifted"] - base_events["shifted"] >= 162
print(json.dumps({"sage":sage.version.version,"passed":nchecks,
                  "baseline":dict(base_events),"mixed":dict(mixed_events - base_events),
                  "graphs":dict(events - mixed_events),"events":dict(events)}))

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


def test_case(run,scale,d,schedule,head,tail):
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
    run.stdin.close()
    assert run.wait()==0
assert nchecks==222 and events["lastpair"] and events["interior"] and events["separate"]
print(json.dumps({"sage":sage.version.version,"passed":nchecks,"events":dict(events)}))

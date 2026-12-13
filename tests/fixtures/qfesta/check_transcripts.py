"""Independent, optional Sage 10.1 audit of the native transcript fixtures.

Uses the existing split-reference arithmetic with the public QFESTA r10
dependencies for the two odd quotients. All randomness, scalar arithmetic,
wire parsing, radicals, normalization, and keys are derived here. The
native source is neither imported nor executed by this file.
"""
from pathlib import Path
import hashlib
import json
import math
import sys
from sage.all import ZZ, GF, EllipticCurve, matrix, identity_matrix, prime_range, kronecker_symbol

if not __debug__:
    raise SystemExit("Use Sage with assertions enabled")
if len(sys.argv) != 4:
    raise SystemExit("Usage: sage -python check_transcripts.py R10_DIR settings.json kat.json")
source = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
pins = json.loads((here/"inputs.json").read_text())
for section in ("arithmetic_files", "published_files"):
    for relative, digest in pins[section].items():
        path = (source/relative).resolve()
        if not path.is_relative_to(source) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit("Reference input differs: " + relative)
sys.path[:0] = [str(here), str(source)]
import fixed_setup as fs
import split_reference as sp
fs.utilities.speed_up_sagemath()
settings=json.loads(Path(sys.argv[2]).read_text())
records=json.loads(Path(sys.argv[3]).read_text())
assert len(settings)==len(records)==32
small_primes=list(map(int,prime_range(542)))
assert len(small_primes)==100


class Tape:
    def __init__(self,purpose,*parts):
        assert len(parts)<=3
        parts=parts+(b"",)*(3-len(parts))
        self.base=b"Crucible/QFESTA-Split/v1\0"+domain+bytes([purpose])
        self.base+=b"".join(len(p).to_bytes(8,"big")+p for p in parts)
        self.data=b""
        self.block=0

    def read(self,n):
        while len(self.data)<n:
            self.data+=hashlib.shake_256(self.base+self.block.to_bytes(8,"big")).digest(512)
            self.block+=1
        ans,self.data=self.data[:n],self.data[n:]
        return ans

    def bits(self,n):
        return int.from_bytes(self.read((n+7)//8),"big")%(1<<n)

    def below(self,h):
        for j in range(256):
            u=self.bits((h-1).bit_length())
            if u<h:
                return u
        raise ValueError("integer cap")


def square_pair(r,s):
    if not r:
        return 0,0
    m,x,y=r,1,0
    def rotate(l,x,y):
        if l==2:
            a,b=1,1
        elif l%4==1:
            t=next((c for c in range(2,258) if kronecker_symbol(c,l)==-1),None)
            if t is None:
                return None
            a=pow(t,l//4,l)
            if a*a%l!=l-1:
                return None
            prev,a=l,min(a,l-a)
            while a*a>l:
                prev,a=a,prev%a
            b=math.isqrt(l-a*a)
            if a*a+b*b!=l:
                return None
        else:
            return None
        v=s.bits(3)
        if v&1:
            a,b=b,a
        if v&2:
            a=-a
        if v&4:
            b=-b
        return x*a-y*b,x*b+y*a
    for q in small_primes:
        k=0
        while m%q==0:
            k+=1
            m//=q
        if k:
            x,y=x*(q**(k//2)),y*(q**(k//2))
            if k%2:
                pair=rotate(q,x,y)
                if pair is None:
                    return None
                x,y=pair
    if m>1:
        pair=rotate(m,x,y)
        if pair is None:
            return None
        x,y=pair
    assert x*x+y*y==r
    return x,y


def sample(d,s):
    h=4*d*(N-d)
    a=h//p
    zmax=math.isqrt(a)
    for trial in range(1,(1<<21)+1):
        z=s.below(2*zmax+1)-zmax
        tmax=math.isqrt(a-z*z)
        t=s.below(2*tmax+1)-tmax
        pair=square_pair(h-p*(z*z+t*t),s)
        if pair is None:
            continue
        x,y=pair
        if (x-t)%2 or (y-z)%2:
            continue
        assert x*x+y*y+p*(z*z+t*t)==h
        return ((x-t)//2,(y-z)//2,z,t),trial
    raise ValueError("norm cap")


def quotient(d,tape):
    gamma,trial=sample(d,tape)
    mats=[identity_matrix(ZZ,2)]+[matrix(ZZ,M) for M in v["actions"]]
    A=sum(c*m for c,m in zip(gamma,mats))%N
    assert int(A.det())%N==d*(N-d)%N
    U,V=[int(s)*P+int(t)*Q for s,t in A.columns()]
    O=E(0)
    pts=sp.image(E,E,(N-d)*P,(N-d)*Q,U,V,e,[(P,O),(Q,O),(P+Q,O)],{},True)
    sel=[(pts[0][j],pts[1][j]) for j in (0,1) if pts[0][j].weil_pairing(pts[1][j],N)==g**d]
    assert len(sel)==1
    return sel[0],trial


def coord(a):
    return (int(a.polynomial()[0]),int(a.polynomial()[1]))


def draw_point(C,tape,three=False,avoid=None):
    for i in range(1024):
        x=F(tape.below(p))+F.gen()*tape.below(p)
        sign=tape.bits(1)
        T=C.lift_x(x,all=True)
        if not T or (sign and len(T)==1):
            continue
        R=sorted(T,key=lambda q:coord(q[1]))[sign]
        if three:
            R=((p+1)//3)*R
            if R:
                assert not 3*R
                return R
        else:
            R=((p+1)//N)*R
            top=(N//2)*R
            if top and top!=avoid:
                assert not 2*top
                return R
    raise ValueError("point cap")


def word(a):
    return int.from_bytes(a,'big')


def field(s):
    assert len(s)==2*fw
    x,y=word(s[:fw]),word(s[fw:])
    assert max(x,y)<p
    return F(x)+y*F.gen()


def digits(h,x,k):
    if k==1:
        assert x in (1,-1)
        return int(x==-1)
    l=k//2
    a=digits(h**(1<<(k-l)),x**(1<<(k-l)),l)
    return a+(digits(h**(1<<l),x/h**a,k-l)<<l)


def unpack(raw,degree):
    assert len(raw)==size
    A=field(raw[:2*fw])
    assert A**2!=4
    C=EllipticCurve(F,[0,A,0,1,0])
    t=Tape(3,raw[:2*fw])
    U=draw_point(C,t)
    V=draw_point(C,t,avoid=(N//2)*U)
    z=U.weil_pairing(V,N)
    assert z**(N//2)==-1
    det=digits(z,g**degree,e)
    a,b,r=[word(raw[i:i+sw]) for i in range(2*fw,len(raw),sw)]
    assert max(a,b,r)<N and (a%2 or b%2)
    if a%2:
        c,d=r,(det+b*r)*pow(a,-1,N)%N
    else:
        c,d=(a*r-det)*pow(b,-1,N)%N,r
    X,Y=a*U+b*V,c*U+d*V
    assert X.weil_pairing(Y,N)==g**degree
    return X,Y


def aligned(U,V):
    T=(N//4)*U
    r=(2*T)[0]
    A=(U.curve().a2()+U.curve().a1()**2/4+3*r)/(T[0]-r)
    M=EllipticCurve(F,[0,A,0,1,0])
    h=next(f for f in U.curve().isomorphisms(M) if f(T)[0]==1 and f(2*T)[0]==0)
    return h(U),h(V)


def orient(U,V):
    return (-U,-V) if coord(U[1])>coord(-U[1]) else (U,V)


def walk(U,V,tape,n):
    C=U.curve()
    x,y=draw_point(C,tape,three=True).xy()
    a,b=(3*x*x+2*C.a2()*x+1)/y,2*y
    M=EllipticCurve(F,[a,0,b,0,0])
    h=next(h for h in C.isomorphisms(M)
           if h(U)[0]==U[0]-x and h(V)[0]==V[0]-x)
    U,V=h(U),h(V)
    for _ in range(n):
        w=(-b)**pow(3,-1,(p*p-1)//3)*zeta**tape.below(3)
        assert w**3==-b
        delta=a*w-3*w*w
        s,t=a-6*w,3*a*w*w-a*a*w+9*b
        next_model=EllipticCurve(F,[s,0,t,0,0])
        T=M(0,0)
        assert not 3*T and T
        # Use an actual Sage isogeny and one isomorphism for the three
        # marked images. The native implementation uses only x arithmetic.
        q=M.isogeny(T)
        expected=[r[0]+a*b/r[0]+b*b/r[0]**2+delta for r in (U,V,U+V)]
        R,S=q(U),q(V)
        h=next(h for h in q.codomain().isomorphisms(next_model)
               if [h(W)[0] for W in (R,S,R+S)]==expected)
        U,V=h(R),h(S)
        a,b,M=s,t,next_model
    return orient(*aligned(U,V))


def prefix(k):
    return b"QFS\x01"+bytes([k,v["scale"]])+e.to_bytes(2,"big")


def dec_with_reference(L,R,alpha,mid,Pm):
    X,Y=L
    W,Z=R
    X,Y=d*X,d*Y
    W,Z=pow(alpha,-1,N)*W,alpha*Z
    C1,C2=X.curve(),W.curve()
    O=C1(0)
    assert X.weil_pairing(Y,N)*W.weil_pairing(Z,N)==1
    ans=sp.image(C1,C2,X,Y,W,Z,e,[(O,W),(O,Z),(O,W+Z)],{},True)
    Ct=3**(3*b)
    hits=[(ans[0][j],ans[1][j]) for j in (0,1)
          if ans[0][j].weil_pairing(ans[1][j],N)==W.weil_pairing(Z,N)**Ct]
    assert len(hits)==1 and len(mid.automorphisms())==2
    U,V=hits[0]
    maps=U.curve().isomorphisms(mid)
    assert len(maps)==2
    assert any(h(U)==int(Ct*beta%N)*Pm for h in maps)


for v,r in zip(settings,records):
    assert r["scale"]==v["scale"]
    p,e,b,d,D=int(v["p"]),v["a"],v["b1"],int(v["D1"]),int(v["D2"])
    N=2**e
    F=GF(p**2,modulus=[1,0,1],name="i")
    def parse(xy):
        a,h=map(int,xy)
        return F(a)+h*F.gen()
    zeta=parse(v["zeta3"])
    E=EllipticCurve(F,[1,0])
    P,Q=[E(*map(parse,z)) for z in v["basis"]]
    g=P.weil_pairing(Q,N)
    fw,sw=(p.bit_length()+7)//8,(e+7)//8
    size=2*fw+3*sw
    domain=hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode('ascii')).digest()
    seed,msg,pk,sk,ct,key,fallback=[bytes.fromhex(r[k]) for k in
            ("seed","message","pk","sk","ct","key","truncated_ct_fallback")]
    assert pk[:8]==prefix(1) and ct[:8]==prefix(2) and sk[:8]==prefix(3)
    assert len(msg)==(e+5)//8 and word(msg)<N//4 and len(seed)==64
    beta=2*word(msg)+1
    coins=Tape(1,seed)
    alpha=2*coins.bits(e-1)+1
    z=coins.read(49)
    assert sk[8:8+sw]==alpha.to_bytes(sw,'big') and sk[8+sw:57+sw]==z
    raw=sk[57+sw:]
    assert raw[6*fw:]==pk
    mid=EllipticCurve(F,[0,field(raw[:2*fw]),0,1,0])
    Pm=mid(field(raw[2*fw:4*fw]),field(raw[4*fw:6*fw]))
    (X,Y),count1=quotient(d,coins)
    first,Qm=orient(*aligned(X,Y))
    assert first==Pm and first.curve()==mid
    U,V=walk(Pm,Qm,coins,b)
    pk_pair=unpack(pk[8:],d*3**b)
    assert (alpha*U,pow(alpha,-1,N)*V)==pk_pair
    L=unpack(ct[8:8+size],D)
    R=unpack(ct[8+size:],d*3**(3*b))
    coins=Tape(2,pk,msg)
    base,count2=quotient(D,coins)
    X,Y=aligned(*base)
    assert orient(beta*X,pow(beta,-1,N)*Y)==L
    X,Y=walk(*pk_pair,coins,2*b)
    assert orient(beta*X,pow(beta,-1,N)*Y)==R
    dec_with_reference(L,R,alpha,mid,Pm)
    assert Tape(4,pk,ct,msg).read(49)==key
    assert Tape(5,pk,ct[:-1],z).read(49)==fallback
    print(v["scale"],count1,count2,"all checks OK",flush=True)
print(json.dumps({"verified":len(records),"radical_steps":sum(3*v["b1"] for v in settings),
                  "reference_counts":dict(sp.counts)}))

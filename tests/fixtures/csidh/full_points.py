"""Regenerate synthetic CSIDH known answers with sage -python.

This oracle uses full points on a Weierstrass curve and PARI's Vélu
quotients. Its inverse steps use a twist. It never runs the native adapter,
batches primes or uses x-only formulas. The seed determines the exponents
and the first validation draw. The native path consumes additional bytes
when choosing generators, which do not affect the resulting curve.
"""
import hashlib
import json
import math
import sys
from pathlib import Path


def stream(n, label):
    seed = f'crucible-csidh-test-v1/{n}/{label}'.encode('ascii')
    return iter(hashlib.shake_256(seed).digest(32768))


def sample(n, tape):
    out = []
    while len(out) < n:
        b = next(tape)
        if b < 253:
            out.append((b % 11) - 5)
    return out


def parameters(n):
    small = [int(pari.prime(j+2)) for j in range(n-1)]
    q = int(pari.nextprime(small[-1]+1))
    scale = 4 * math.prod(small)
    while not pari.isprime(q*scale-1):
        q = int(pari.nextprime(q+1))
    return q*scale-1, small+[q]


def curve(a, p):
    return pari.ellinit([0, a, 0, 1, 0], p)


def certificate(a, p, primes, tape, width):
    if not 0 <= a < p or (a*a-4) % p == 0:
        raise ValueError("Invalid curve")
    for _ in range(64):
        x = int.from_bytes(bytes(next(tape) for _ in range(width+16)), 'little') % p
        t = x * (x*x+a*x+1) % p
        if not t:
            continue
        sign = 1 if pow(t, (p-1)//2, p) == 1 else -1
        point = [sign*x % p, pow(sign*t, (p+1)//4, p)]
        e = curve(sign*a % p, p)
        if not e.ellisoncurve(point) or len(e.ellmul(point, p+1)) != 1:
            raise ValueError("Invalid point order")
        divisor = math.prod(q for q in primes if len(e.ellmul(point, (p+1)//q)) > 1)
        if divisor**2 > 16*p:
            return
    raise RuntimeError("Validation exhausted")


def step(a, q, p):
    e = curve(a, p)
    for _ in range(128):
        r = e.ellmul(e.random(), (p+1)//q)
        if len(r) > 1:
            break
    if len(r) == 1 or len(e.ellmul(r, q)) != 1:
        raise ValueError("Kernel order")
    other, phi = e.ellisogeny(r)
    # Move the image of the marked two-torsion point back to x=0,
    # then normalize using the unique square root that is a square.
    x, y = map(int, pari.ellisogenyapply(phi, [0, 0]))
    a2, a4, a6 = int(other[1]), int(other[3]), int(other[4])
    if y != 0 or (x**3+a2*x*x+a4*x+a6) % p:
        raise ValueError("Marked point")
    linear = (3*x*x+2*a2*x+a4) % p
    scale = pow(linear, (p+1)//4, p)
    if scale**2 % p != linear or pow(scale, (p-1)//2, p) != 1:
        raise ValueError("Montgomery normalization")
    return (3*x+a2) * pow(scale, -1, p) % p


def action(a, vector, primes, p):
    for power, q in reversed(list(zip(vector, primes))):
        if power < 0:
            a = -a % p
        for _ in range(abs(power)):
            a = step(a, q, p)
        if power < 0:
            a = -a % p
    return a


def generate(n):
    p, primes = parameters(n)
    width = (p.bit_length()+7)//8
    private = sample(n, stream(n, 'keygen'))
    a = action(0, private, primes, p)
    enc = stream(n, 'encaps')
    certificate(a, p, primes, enc, width)
    ephemeral = sample(n, enc)
    b = action(0, ephemeral, primes, p)
    certificate(b, p, primes, stream(n, 'decaps'), width)
    z = action(a, ephemeral, primes, p)
    if z != action(b, private, primes, p):
        raise ValueError("Action does not commute")
    pk, ct, shared = (x.to_bytes(width, 'little') for x in (a, b, z))
    sk = bytes(x % 256 for x in private) + pk
    digest = hashlib.sha3_256(b'CRUCIBLE-CSIDH-KEM-v1'+n.to_bytes(2, 'big')+pk+ct+shared)
    return dict(n=n, p=hex(p), last_prime=primes[-1], pk=pk.hex(), sk=sk.hex(),
                ct=ct.hex(), key=digest.hexdigest())


if __name__ == '__main__':
    from sage.all import pari
    output = Path(sys.argv[1])
    rows = []
    for n in range(11, 75):
        pari.setrand(2026121300+n)
        rows.append(generate(n))
        output.write_text(json.dumps(rows, indent=2, sort_keys=True)+'\n')
        print('Verified', n, flush=True)

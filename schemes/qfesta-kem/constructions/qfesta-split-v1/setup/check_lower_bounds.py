"""Lower bounds for selected norm distributions, without sampling.

Each certificate covers a fixed initial segment of a deterministic order on
the signed disk. See CORRECTNESS.md. Run with ordinary unoptimized Python.
"""
import json
from math import isqrt
from pathlib import Path
import sys

if not __debug__:
    raise SystemExit("Checks need assertions enabled")
HERE = Path(__file__).resolve().parent
PRIMES = [i for i in range(2, 542) if all(i % j for j in range(2, isqrt(i)+1))]
assert len(PRIMES) == 100
UNIT = 1 << 64
TARGET = UNIT >> 14


def jacobi(a, n):
    assert (n & 1) and n > 0
    s = 1
    a %= n
    while a:
        while a % 2 == 0:
            a //= 2
            if n % 8 in (3, 5):
                s = -s
        if a % 4 == n % 4 == 3:
            s = -s
        a, n = n % a, a
    return s if n == 1 else 0


def represent(n):
    if n == 2:
        return True
    if n % 4 != 1:
        return False
    for u in range(2, 258):
        if jacobi(u, n) == -1:
            break
    else:
        return False
    b = pow(u, (n-1)//4, n)
    if b*b % n != n-1:
        return False
    a, b = n, min(b, n-b)
    for _ in range(2*n.bit_length()+2):
        if b*b <= n:
            return b*b + isqrt(n-b*b)**2 == n
        a, b = b, a % b
    return False


OK = {q: represent(q) for q in PRIMES}
assert all(OK[q] == (q % 4 != 3) for q in PRIMES)


def guaranteed(v):
    """Sufficient for success on at least half of all orientation draws."""
    assert v > 0
    rotated = False
    for q in PRIMES:
        if v % q:
            continue
        odd = False
        while v % q == 0:
            v //= q
            odd = not odd
        if odd:
            if not OK[q]:
                return False
            rotated = True
    if v != 1:
        return represent(v)
    return rotated


def certificate(p, N, r):
    L = 4*r*(N-r)
    H = L//p
    R = isqrt(H)
    assert p % 4 == 3 and L % p
    visited, signed, witnesses, mass = 0, 0, 0, 0
    # Symmetry in signs and order applies to validity. Swapping coordinates
    # changes their sampling weights, so count the two weights separately.
    for z in range(R, -1, -1):
        T = isqrt(H-z*z)
        for w in range(min(z, T)+1):
            copies = (2 if z else 1) * (2 if w else 1)
            amount = copies * (2 if z != w else 1)
            visited += 1
            signed += amount
            if guaranteed(L-p*(z*z+w*w)):
                witnesses += amount
                for bound in ([T, isqrt(H-w*w)] if z != w else [T]):
                    mass += (UNIT*copies)//(2*(2*R+1)*(2*bound+1))
                if mass >= TARGET:
                    return dict(visited=visited, signed=signed, witnesses=witnesses,
                                last=[z,w], bound_units=mass)
    raise ValueError("Insufficient lower bound")


def rejected_scale_nine():
    """Check each possible coordinate pair before the random orientations."""
    N = 2**33
    d, p = 2**11 - 3**6, 3*49*N-1
    L = 4*d*(N-d)
    H = L//p
    signed = 0
    residuals = set()
    for z in range(-isqrt(H), isqrt(H)+1):
        t = isqrt(H-z*z)
        for w in range(-t, t+1):
            signed += 1
            v = L-p*(z*z+w*w)
            residuals.add(v)
            # A pure square with no orientation would need separate treatment.
            assert v > 0 and isqrt(v)**2 != v and not guaranteed(v)
    assert (signed, len(residuals)) == (109, 18)
    return dict(scale=9, degree="d", prime=p, signed=signed, residuals=len(residuals),
                sampler_support=0)


def run():
    out = dict(unit_denominator=UNIT, target_units=TARGET,
               excluded=rejected_scale_nine(), certificates=[])
    setups = json.loads((HERE / "settings.json").read_text())
    for row in setups:
        t = row["scale"]
        for label, field, largest in (("d", "D1", 40), ("D", "D2", 20)):
            if t <= largest:
                result = certificate(int(row["p"]), 1 << row["a"], int(row[field]))
                out["certificates"].append(dict(scale=t, degree=label, **result))
                print(t, label, result["visited"], result["bound_units"], flush=True)
    return out


if __name__ == "__main__":
    proof = run()
    expected = HERE / "lower-bounds.json"
    data = json.dumps(proof, indent=2) + "\n"
    if sys.argv[1:] == ["--generate"]:
        expected.write_text(data)
    elif expected.read_text() != data:
        raise SystemExit("Lower bound certificate mismatch")

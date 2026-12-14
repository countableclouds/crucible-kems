"""Check the small CSIDH class groups and the ideal exponent distribution.

Run with sage -python. See schemes/csidh-kem/DISTRIBUTION.md for the proof.
The only inputs are public field parameters and quadratic forms. No curves,
keys or challenges are processed. The only outputs are aggregate counts.
"""

from fractions import Fraction
import json
from math import isqrt, prod
from pathlib import Path

import numpy as np
from sage.all import ZZ, pari, prime_range


# For discriminant -p, each (a, b, order) determines c = (p + b*b)/(4*a).
# These are witnesses. The verifier checks the orders and independence.
WITNESSES = {
    11: [(3, 1, 2539189)],
    12: [(3, 1, 19872419)],
    13: [(3, 1, 151888035)],
    14: [(3, 1, 1231035141)],
    15: [(3, 1, 7095936453)],
    16: [(6110807027, 1867518797, 63522014781)],
    17: [(937, 499, 635043315085)],
    18: [(1409, 741, 4253267245423)],
    19: [(1933, 415, 9254266818381), (16773741170571, -8248875950503, 3)],
    20: [(2957, 889, 367370168617933)],
}
# Minimum and maximum multiplicities, ordered equal pairs, total variation.
EXPECTED = {
    11: (37093, 37814, 10686269300911297, Fraction(2499430116606550, 2173380766761223437)),
    12: (51987, 53295, 165220538876524613, Fraction(61073968661370868, 26729213015866953471)),
    13: (74995, 76451, 2615577780236803957, Fraction(1756974252974817706, 1747862303470772255195)),
}


def check_subgroup(forms, orders, identity):
    """Check either a cyclic subgroup or a cyclic subgroup times C3."""
    assert len(forms) == len(orders) in (1, 2)
    for form, order in zip(forms, orders):
        assert order > 1 and form**order == identity
        residual = order
        for ell in map(int, ZZ(order).prime_divisors(proof=True)):
            assert pari(ell).isprime() and form**(order // ell) != identity
            while residual % ell == 0:
                residual //= ell
        assert residual == 1
    if len(forms) == 2:
        assert orders[1] == 3 and orders[0] % 3 == 0
        assert forms[0]**(orders[0] // 3) not in (forms[1], forms[1]**2)
    return prod(orders)


def odd_sieve_line(inert):
    """Upper bound (slope * y + offset) / denominator via Bonferroni."""
    scale = 10**13
    count = len(inert)
    low = sum(scale // ell for ell in inert)
    high = low + count
    slope = 2 * scale**2 - 2 * scale * low + high**2
    offset = 2 * scale**2 * (1 + count + count * (count - 1) // 2)
    return slope, offset, 4 * scale**2


def class_bound(p, odd_primes):
    """Count an upper bound on reduced forms, with a split at sqrt(X)."""
    x = isqrt(p // 3)
    m = isqrt(x)
    assert m <= 17_000_000
    cutoff = min(x, max(m, 16_000_000))
    z = 180_000
    inert = [ell for ell in odd_primes
             if ell <= max(m, z) and pow(-p, (ell - 1) // 2, ell) == ell - 1]
    lines = [odd_sieve_line([ell for ell in inert if ell <= limit])
             for limit in (3000, 10_000, 30_000, 90_000, z)]
    # Entry i stands for the odd integer 2*i+1. A prefix sum up to
    # index (k-1)//2 counts the remaining odd integers through k.
    long = np.ones((cutoff + 1) // 2, dtype=np.uint8)
    for ell in inert:
        if ell <= z:
            long[ell // 2::ell] = 0
    short = long[:(m + 1) // 2].copy()
    for ell in inert:
        if ell > z:
            short[ell // 2::ell] = 0
    small = 2 * np.flatnonzero(short) + 1
    prefix = long.cumsum(dtype=np.int32)
    result = 0
    for pos in range(0, len(small), 400_000):
        caps = x // small[pos:pos + 400_000]
        exact = caps[caps <= cutoff]
        result += int(prefix[(exact - 1) // 2].sum(dtype=np.int64))
        for y in caps[caps > cutoff].tolist():
            result += min((a * y + b) // d for a, b, d in lines)
    return 2 * result - len(small)**2


def group_size(n, p, odd_primes):
    """The fundamental class number is odd, so the next multiple is 3h."""
    assert p > 3 and p % 8 == 3 and pari(p).isprime()
    forms, orders = [], []
    for a, b, order in WITNESSES[n]:
        c, remainder = divmod(p + b*b, 4*a)
        assert a > 0 and remainder == 0
        forms.append(pari.Qfb(a, b, c))
        orders.append(order)
    h = check_subgroup(forms, orders, pari.Qfb(1, 1, (p + 1) // 4))
    upper = class_bound(p, odd_primes)
    assert h % 2 and h <= upper < 3*h
    return 3*h, upper


def class_steps(p, primes, size):
    """PARI suggests coordinates. Check them in discriminant -4p by composition."""
    field = pari.bnfinit(pari(f"x^2-x+{(p + 1) // 4}"), 1)
    group = pari.bnrinit(field, 2, 1)
    orders = list(map(int, group[4][1]))
    forms = []
    for ideal in group[4][2]:
        matrix = pari.idealhnf(field, ideal)
        c = int(matrix[1, 1])
        a, b = int(matrix[0, 0]), int(matrix[0, 1])
        assert matrix[1, 0] == 0 and a % c == b % c == 0
        a, t = a // c, 2 * (b // c) + 1
        assert a > 0 and a % 2 and (t*t + p) % a == 0
        forms.append(pari.qfbred(pari.Qfb(a, 2*t, (t*t + p) // a)))
    one = pari.Qfb(1, 0, p)
    assert check_subgroup(forms, orders, one) == size
    steps = []
    for ell in primes:
        ideal = pari.idealadd(field, ell, pari("x"))
        coords = list(map(int, pari.bnrisprincipal(group, ideal, 0)))
        assert len(coords) == len(forms)
        value = one
        for form, exponent in zip(forms, coords):
            value *= form**exponent
        assert value == pari.qfbred(pari.Qfb(ell, 2, (p + 1) // ell))
        steps.append(tuple((coords + [0])[:2]))
    m, r = (orders + [1])[:2]
    total = [sum(s[i] for s in steps) % k for i, k in enumerate((m, r))]
    assert any(total) and all(3*v % k == 0 for v, k in zip(total, (m, r)))
    return m, r, steps


def add_window(table, dest, z, start, m, r):
    """Read translated intervals, using count(g) = count(-g) on each round."""
    z %= r
    if z > r // 2:
        z, start = r - z, -start - len(dest) + 1
        dest = dest[::-1]
    row = table[z]
    while len(dest):
        start %= m
        if z == 0 and start > m // 2:
            width = min(m - start, len(dest))
            dest[:width] += row[m - start - width + 1:m - start + 1][::-1]
        else:
            width = min(len(row) - start, len(dest))
            dest[:width] += row[start:start + width]
        start += width
        dest = dest[width:]


def multiplicities(m, r, steps):
    """Convolve eleven equally likely shifts for each prime, using integers."""
    size = m * r
    assert m % 2 and r in (1, 3) and size <= 455664105 and len(steps) <= 13
    lengths = [m // 2 + 1] + [m] * (r // 2)
    assert sum(lengths) == (size + 1) // 2
    table = [np.zeros(length, dtype=np.uint16) for length in lengths]
    table[0][0] = 1
    for i, (a, b) in enumerate(steps, 1):
        total = 11**i
        final = i == len(steps)
        if not final:
            following = [np.empty_like(row) for row in table]
        low, high, mass, equal, distance = total, 0, 0, 0, 0
        for z, length in enumerate(lengths):
            for pos in range(0, length, 65536):
                block = np.zeros(min(65536, length - pos), dtype=np.uint32)
                for shift in range(-5, 6):
                    add_window(table, block, z - b*shift, pos - a*shift, m, r)
                # In this odd-order group only the identity is self-inverse.
                once = z == 0 and pos == 0
                mass += 2 * int(block.sum(dtype=np.uint64)) - once * int(block[0])
                low = min(low, int(block.min()))
                high = max(high, int(block.max()))
                if final:
                    assert len(block) * max(high**2, high*size, total) < 2**63
                    v = block.astype(np.int64)
                    equal += 2 * int((v*v).sum()) - once * int(v[0])**2
                    distance += 2 * int(np.abs(v*size - total).sum()) - once * abs(int(v[0])*size - total)
                else:
                    assert high < 2**16
                    following[z][pos:pos + len(block)] = block
        assert mass == total
        if not final:
            table = following
            del following
    return low, high, equal, Fraction(distance, 2*size*total)


def main():
    if not __debug__:
        raise RuntimeError("This check requires assertions.")
    vectors = json.loads(Path(__file__).with_name("vectors.json").read_bytes())
    limit = max(isqrt(isqrt(int(row["p"], 16) // 3)) for row in vectors[:10])
    assert limit < 17_000_000
    odd_primes = list(map(int, prime_range(3, max(limit, 180_000) + 1)))
    assert all(pari(q).isprime() for q in odd_primes)
    assert odd_primes == sorted(set(odd_primes))
    for n, row in zip(WITNESSES, vectors[:10], strict=True):
        p = int(row["p"], 16)
        primes = odd_primes[:n - 1] + [row["last_prime"]]
        assert n == row["n"] and p == 4 * prod(primes) - 1
        assert primes[-1] in odd_primes[n - 1:]
        size, upper = group_size(n, p, odd_primes)
        result = dict(n=n, classes=size, fundamental_upper=upper)
        if n in EXPECTED:
            params = class_steps(p, primes, size)
            low, high, pairs, tv = multiplicities(*params)
            assert (low, high, pairs, tv) == EXPECTED[n]
            result.update(minimum=low, maximum=high, equal_pairs=pairs, variation=str(tv))
        print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()

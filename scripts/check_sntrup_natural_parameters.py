#!/usr/bin/env python3
"""Reproduce release 4's arithmetic selection with Sage, without modifying it.

No attack heuristic or security-bit target participates in parameter selection.
Finite-field primality/irreducibility do not establish computational hardness.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crucible_schemes import catalogue as c


def main():
    from sage.all import GF, PolynomialRing, ZZ, prime_range
    selected, considered = [], 0
    for degree in prime_range(5, 654):
        p = int(degree)
        if p % 4 != 1:
            continue
        considered += 1
        w = max(1, 288*p//653)
        for modulus in prime_range(16*w+1, 16*p+1):
            q = int(modulus)
            if q % 6 != 1:
                continue
            ring = PolynomialRing(GF(q), 'x')
            x = ring.gen()
            if (x**p-x-1).is_irreducible():
                assert ZZ(p).is_prime(proof=True) and ZZ(q).is_prime(proof=True)
                assert q < 16384 and 2*p >= 3*w
                selected.append({'p': p, 'q': q, 'w': w, 'polynomial': f'x^{p}-x-1'})
                break
    declared = [row['parameters'] for row in c.construction('sntrup', '4')['configurations']]
    if selected != declared or considered != 56:
        raise ValueError('The frozen progression differs from its arithmetic rule')
    print(json.dumps({'considered_degrees': considered, 'selected_configurations': len(selected),
        'scope': 'Exact arithmetic selection; no hardness, native refinement or admission claim.'}))


if __name__ == '__main__':
    main()

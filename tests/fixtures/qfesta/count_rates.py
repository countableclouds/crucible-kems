"""Evaluate the exact QFESTA one-try rate for small disks.

See NORM-RATE.md. The calculation uses no draws or primality oracle.
Optional comparison with norm_driver.c includes rejected coordinates.
"""
import argparse
from fractions import Fraction
import io
import json
from math import isqrt
from pathlib import Path
import subprocess
import sys

import rate_check

sys.path.insert(0, str(rate_check.SETUP))
try:
    import check_lower_bounds as original
finally:
    sys.path.pop(0)


def square_exclusion(case):
    """Classify the norm target modulo p and exclude squares in the disk."""
    _, _, p, value, height, radius = case
    assert p % 8 == 7 and value % 8 == 4 and 0 < 4*value < p*p
    assert height == value//p and radius == isqrt(height) and value % p
    root = pow(value, (p+1)//4, p)
    if (root*root - value) % p:
        assert (root*root + value) % p == 0
        return "nonsquare"
    assert min(root, p-root)**2 > value
    return "outside"


def accepted_halves(value):
    """Number of successful orientation halves, given square_exclusion()."""
    assert value > 0
    m = value
    for q in original.PRIMES:
        if m == 1:
            break
        odd = False
        while m % q == 0:
            m //= q
            odd = not odd
        if odd and q % 4 == 3:
            return 0
    if m != 1:
        if m % 4 != 1:
            return 0
        c = next((c for c in range(2, 258) if original.jacobi(c, m) == -1), None)
        if c is None or pow(c, (m-1)//2, m) != m-1:
            return 0
    return 2 - (value & 1)


def compare(driver, case, batch):
    scale, degree, p, value, height, radius = case
    tape = bytearray([scale, ord(degree)])
    for z, w, _ in batch:
        t = isqrt(height-z*z)
        start = (z+radius).to_bytes(((2*radius).bit_length()+7)//8, "big")
        start += (w+t).to_bytes(((2*t).bit_length()+7)//8, "big")
        assert len(start)+101 <= 160
        tape.append(len(start))
        tape.extend(start.ljust(160, b"\x00"))
    reader = io.BytesIO(subprocess.check_output([driver], input=tape, timeout=120))
    # All configurations checked here have e < 384, and all four
    # coefficients have absolute value below N/2. The driver returns
    # residues modulo N, padded to 49 bytes.
    e = 3*(scale+2)
    assert e < 384 and isqrt(value) + radius < 1 << e

    def scalar():
        data = reader.read(49)
        assert len(data) == 49
        v = int.from_bytes(data, "big")
        assert v < 2**e
        return v if v < 2**(e-1) else v - 2**e

    for z, w, expected in batch:
        hits = 0
        for _ in range(2):
            flag = reader.read(1)
            assert flag in (b"\x00", b"\x01")
            if flag == b"\x01":
                hits += 1
                a, b, c, d = (scalar() for _ in range(4))
                assert (c,d) == (z,w)
                assert (2*a+w)**2 + (2*b+z)**2 + p*(z*z+w*w) == value
        assert hits == expected, (scale, degree, z, w, expected, hits)
    assert not reader.read()


def exact(case, driver=None):
    square_exclusion(case)
    scale, degree, p, value, height, radius = case
    assert height <= 1_000_000
    width = 2*radius+1
    totals = [0]*(radius+1)
    counts = [0, 0, 0]
    batch = []
    signed = 0
    for z in range(radius+1):
        t = isqrt(height-z*z)
        for w in range(min(z,t)+1):
            v = value - p*(z*z+w*w)
            halves = accepted_halves(v)
            assert original.guaranteed(v) == (halves > 0)
            counts[halves] += 1
            copies = (1+(z>0)) * (1+(w>0))
            signed += copies * (1+(z!=w))
            totals[z] += copies*halves
            if z != w:
                totals[w] += copies*halves
            if driver:
                batch.append((z, w, halves))
                if len(batch) == 8192:
                    compare(driver, case, batch)
                    batch.clear()
    if batch:
        compare(driver, case, batch)
    assert signed == sum(2*isqrt(height-z*z)+1 for z in range(-radius,radius+1))
    probability = sum(Fraction(n, 2*width*(2*isqrt(height-z*z)+1))
                      for z, n in enumerate(totals))
    assert Fraction(1, 16384) <= probability <= 1
    return dict(scale=scale, degree=degree, height=height, signed=signed,
                counts=counts, probability=str(probability))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, help="compiled norm_driver.c")
    args = parser.parse_args()
    rate_check.check_inputs()
    cases = list(rate_check.parameters())
    classes = [square_exclusion(c) for c in cases]
    assert classes.count("outside") == 34 and classes.count("nonsquare") == 30
    print("Squares excluded in all 64 cases", flush=True)
    rows = []
    for case in cases:
        if case[4] <= 1_000_000:
            row = exact(case, args.driver.resolve() if args.driver else None)
            rows.append(row)
            print(row["scale"], row["degree"], row["signed"], row["counts"], flush=True)
    expected = Path(__file__).resolve().with_name("small-rates.json")
    assert {"cases": rows} == json.loads(expected.read_bytes())
    print("All 13 exact probabilities match.")


if __name__ == "__main__":
    main()

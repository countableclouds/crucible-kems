"""Check a rate transcript against the native one-trial routine.

This is a separate implementation check. Run rate_check.py verify first.
Evaluate the random polynomial directly in the ordinary monomial basis.
No public-coin verifier code or Python norm predicate is imported here.
"""
import argparse
from hashlib import sha256
import io
import json
from math import isqrt
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
TABLE = HERE.parents[2] / "schemes/qfesta-kem/constructions/qfesta-split-v1/setup/settings.json"
M = 2**521-1

if not __debug__:
    raise SystemExit("Use Python without -O")


def polynomial(a):
    # Convert sum a[j] binomial(x,j) to powers of x once.
    assert len(a) == 128 and all(type(v) is int and 0 <= v < M for v in a)
    coeff = [0]*128
    basis = [1]
    for j, v in enumerate(a):
        for i, b in enumerate(basis):
            coeff[i] = (coeff[i] + v*b) % M
        inv = pow(j+1, -1, M)
        basis = [(left-j*right)*inv % M for left, right in zip([0]+basis, basis+[0])]

    def evaluate(i):
        y = 0
        for term in reversed(coeff):
            y = (i*y+term) % M
        return y
    return evaluate


def sample(degree, scale, row, evaluate, indices, driver):
    p = int(row["p"])
    x = 2**(scale+2)
    y = 1
    while y < 2**scale:
        y *= 3
    n = x**3
    r = x-y if degree == "d" else x*x+x*y+y*y
    assert n == 1 << row["a"] and p == 3*int(row["f"])*n-1
    assert r == int(row["D1" if degree == "d" else "D2"])
    total = 4*r*(n-r)
    h = total // p
    radius = isqrt(h)
    width = 2*radius+1
    length = M // width
    tape = bytearray([scale, ord(degree)])
    hits = []
    assert len(indices) == 160 and indices == sorted(set(indices))
    for i in indices:
        assert type(i) is int and 0 <= i < 65536
        u = evaluate(i)
        z = u // length - radius
        assert -radius <= z <= radius
        t = isqrt(h-z*z)
        copies = M // (2*width*(2*t+1))
        slot = (u % length) // copies
        w = slot//2 - t
        assert -t <= w <= t and (slot % 2 == 0 or (z+w) % 2 == 0)
        start = (z+radius).to_bytes(((2*radius).bit_length()+7)//8, "big")
        start += (w+t).to_bytes(((2*t).bit_length()+7)//8, "big")
        assert len(start)+101 <= 160
        # Fix all signs and all but the first swap bit. The driver toggles
        # the first swap and returns the two actual native results.
        tape.append(len(start))
        tape.extend(start.ljust(160, b"\x00"))
        hits.append((z,w))
    raw = subprocess.check_output([driver], input=bytes(tape), timeout=60)
    reader = io.BytesIO(raw)

    def coefficient():
        buf = reader.read(49)
        assert len(buf) == 49
        v = int.from_bytes(buf, "big")
        assert v < n
        return v-n if 2*v >= n else v

    accepted = 0
    for z, w in hits:
        wins = 0
        for _ in range(2):
            b = reader.read(1)
            assert b in [b"\x00", b"\x01"]
            if b == b"\x01":
                a, b, c, d = (coefficient() for _ in range(4))
                assert (c,d) == (z,w)
                assert (2*a+w)**2+(2*b+z)**2+p*(z*z+w*w) == total
                wins += 1
        assert wins == 2-((z+w) % 2)
        accepted += wins
    assert reader.read() == b""
    return {"scale":scale, "degree":degree, "hits":len(hits), "calls":2*len(hits),
            "accepted":accepted, "output_sha256":sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path)
    parser.add_argument("challenge", type=Path)
    parser.add_argument("response", type=Path)
    args = parser.parse_args()
    evaluate = polynomial(json.loads(args.challenge.read_bytes()))
    table = json.loads(TABLE.read_bytes())
    response = json.loads(args.response.read_bytes())
    assert len(table) == 32 and len(response) == 64
    rows = []
    for i, (scale, degree, indices) in enumerate(response):
        setting = table[i//2]
        assert setting["scale"] == scale and degree == "dD"[i%2]
        rows.append(sample(degree, scale, setting, evaluate, indices, args.driver.resolve()))
    report = {name:sum(row[name] for row in rows) for name in ["hits","calls","accepted"]}
    report.update(rows=rows, inputs={f.name:sha256(f.read_bytes()).hexdigest() for f in
                                   [args.challenge, args.response, TABLE]})
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

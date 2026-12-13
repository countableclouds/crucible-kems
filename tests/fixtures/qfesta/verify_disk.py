"""Check witness lists for the finite QFESTA Split norm sampler. Python 3.11+.

Only the public settings and the original integer predicate are required.
No sieve, sampler output, random seed or third-party number library is used.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from math import isqrt
from pathlib import Path
import sys

if not __debug__:
    raise SystemExit("Run without -O")
UNIT = 1 << 64
TARGET = UNIT >> 14


def integers(data):
    """Canonical unsigned LEB128. Zero ends the current row."""
    n = k = 0
    for c in data:
        n |= (c & 127) << k
        if c >= 128:
            k += 7
            assert k <= 28
        else:
            assert k == 0 or c
            yield n
            n = k = 0
    assert not k


def count(part):
    """Disjoint consecutive rows in descending order of z."""
    setup, p, L, H, R, offset, data = part
    if str(setup) not in sys.path:
        sys.path.insert(0, str(setup))
    from check_lower_bounds import guaranteed
    z, w = R-offset, -1
    T = isqrt(H-z*z)
    pairs = signed = mass = 0
    for delta in integers(data):
        assert z > 0  # the generator deliberately omits (0,0)
        if not delta:
            z -= 1
            w = -1
            T = isqrt(H-z*z)
            continue
        w += delta
        assert 0 <= w <= min(z,T)
        v = L - p*(z*z+w*w)
        assert v > 0 and guaranteed(v), (z,w)
        # v mod 4 = (z²+w²) mod 4. For even v every representation
        # has the required parities. For odd v at least half do.
        copies = 2 if w == 0 else 4
        units = UNIT*copies//(2 if v & 1 else 1)
        pairs += 1
        signed += copies
        mass += units//((2*R+1)*(2*T+1))
        if w != z:
            signed += copies
            mass += units//((2*R+1)*(2*isqrt(H-w*w)+1))
    assert w == -1 and R-offset-z == data.count(b"\0")
    return R-offset-z, pairs, signed, mass


def verify(setup, scale, label, path, jobs):
    assert label in ("d","D") and 1 <= jobs <= 32
    info, = [v for v in json.loads((setup/"settings.json").read_bytes())
             if v["scale"] == scale]
    p, N = int(info["p"]), 1 << info["a"]
    r = int(info["D1" if label == "d" else "D2"])
    assert 0 < r < N and p % 4 == 3
    L = 4*r*(N-r)
    assert L % p
    H = L//p
    R = isqrt(H)
    data = path.read_bytes()
    assert data and data[-1] == 0
    # A zero byte can only terminate a row in a canonical encoding.
    # Keep it in the chunk so a malformed preceding integer is rejected.
    def pieces():
        offset = start = 0
        while start < len(data):
            end = data.find(b"\0",start+(1<<20))+1 or len(data)
            chunk = data[start:end]
            yield (setup.resolve(), p, L, H, R, offset, chunk)
            offset += chunk.count(b"\0")
            start = end
    if jobs == 1:
        results = list(map(count, pieces()))
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            results = list(pool.map(count, pieces()))
    rows, pairs, signed, mass = map(sum, zip(*results))
    assert rows == data.count(b"\0") and TARGET <= mass <= UNIT
    return dict(scale=scale, degree=label, height=H, radius=R, rows=rows,
                positive_or_zero_pairs=pairs, signed_pairs=signed,
                bound_units=mass, unit_denominator=UNIT,
                bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    parser.add_argument("scale", type=int)
    parser.add_argument("degree", choices=["d", "D"])
    parser.add_argument("path", type=Path)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(verify(args.setup, args.scale, args.degree, args.path, args.jobs)))

"""Public-coin rate check for the two bounded QFESTA Split searches.

Draw the challenge ONCE on the verifier's side, after fixing this program,
the predicate and the table. Accept answers only to that draw. A replay of
someone else's challenge checks arithmetic, not the randomness of the draw.
See RATE-CHECK.md for the soundness theorem and limits.
"""
import argparse
from hashlib import sha256
import json
from math import comb, isqrt
from pathlib import Path
import secrets
import sys

HERE = Path(__file__).resolve().parent
SCHEME = HERE.parents[2] / "schemes/qfesta-kem/constructions/qfesta-split-v1"
SETUP = SCHEME / "setup"
TABLE = SETUP / "settings.json"
PREDICATE = SETUP / "check_lower_bounds.py"
PRIME = (1 << 521) - 1
K = 128
DRAWS = 65536
HITS = 160
SCALES = [*range(10, 18), *range(18, 33, 2), *range(36, 65, 4), *range(72, 129, 8)]
PINS = {
    TABLE: "f76dfe5abf5e2c2f1fe62bf589e47ae6888d02f5ab95e935e38dc2b686019000",
    PREDICATE: "959c7cca6ab9b710ff902bf784c22dcb6578d726c042a8e2624c43fec8d84320",
    SCHEME / "specification.txt": "698ba41ec45585646ae58f562a8f2b59300a440a7893d2b426434bd0813b80d7",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_inputs():
    require(__debug__, "Use Python without -O")
    for path, expected in PINS.items():
        require(sha256(path.read_bytes()).hexdigest() == expected, path.name)
    # A prime divisor of PRIME must exceed sqrt(PRIME). See the note.
    x = 4
    for _ in range(519):
        x = (x*x - 2) % PRIME
    require(x == 0, "incorrect field")
    require(0 < K <= HITS < DRAWS < PRIME, "incorrect sample plan")
    require(len(SCALES) == 32, "scale count")
    for floor_bits, risk_bits in [(14, 566), (12, 310)]:
        require((64 * comb(DRAWS, K) << risk_bits) < (comb(HITS, K) << (floor_bits*K)),
                "incorrect family error bound")


def parameters():
    rows = json.loads(TABLE.read_bytes())
    require([row["scale"] for row in rows] == SCALES, "scale order")
    for row in rows:
        n, p = 1 << row["a"], int(row["p"])
        for label, r in [("d", int(row["D1"])), ("D", int(row["D2"]))]:
            value = 4*r*(n-r)
            height, residue = divmod(value, p)
            radius = isqrt(height)
            require(p % 4 == 3 and residue > 0, "bad disk")
            require(2*(2*radius+1)**2 < (1 << 262), "disk exceeds slot budget")
            yield row["scale"], label, p, value, height, radius


def fresh():
    # Independent uniform residues, rejecting the single all-ones value.
    vector = []
    while len(vector) < K:
        a = secrets.randbits(521)
        if a < PRIME:
            vector.append(a)
    return vector


def sequence(vector, count=DRAWS):
    require(type(vector) is list and len(vector) == K and
            all(type(x) is int and 0 <= x < PRIME for x in vector), "invalid challenge")
    a = vector.copy()
    for _ in range(count):
        yield a[0]
        # Ascending order uses the old differences, including the last one.
        for j in range(K-1):
            v = a[j] + a[j+1]
            a[j] = v if v < PRIME else v - PRIME


def decode(u, height, radius, size=PRIME):
    """Unused slots are failures. Never retry to fill a truncated interval."""
    width = 2*radius+1
    block = size // width
    if not block:
        return None
    column, rest = divmod(u, block)
    if column >= width:
        return None
    z = column - radius
    t = isqrt(height - z*z)
    slots = 2*(2*t+1)
    copies = block // slots
    if not copies:
        return None
    j = rest // copies
    if j >= slots:
        return None
    return z, j//2-t, j % 2


def qualifies(case, u, guaranteed):
    _, _, p, value, height, radius = case
    result = decode(u, height, radius)
    if result is None:
        return False
    z, w, half = result
    rem = value - p*(z*z + w*w)
    # Credit both abstract parity slots if even, one if odd. The half
    # labels need not agree with the sampler's choice of orientation bit.
    return (not half or rem % 2 == 0) and guaranteed(rem)


def answer(cases, draws, guaranteed):
    response = []
    for case in cases:
        hits = []
        for i, u in enumerate(draws):
            if qualifies(case, u, guaranteed):
                hits.append(i)
                if len(hits) == HITS:
                    break
        print(case[0], case[1], len(hits), flush=True)
        require(len(hits) == HITS, "insufficient hits, keep this challenge")
        response.append([case[0], case[1], hits])
    return response


def verify(cases, draws, response, guaranteed):
    require(type(response) is list and len(response) == len(cases) == 64, "case count")
    for case, row in zip(cases, response):
        require(type(row) is list and len(row) == 3 and type(row[0]) is int
                and row[:2] == list(case[:2]), "case order")
        hits = row[2]
        require(type(hits) is list and len(hits) == HITS, "hit count")
        last = -1
        for index in hits:
            require(type(index) is int and last < index < DRAWS, "invalid or repeated index")
            require(qualifies(case, draws[index], guaranteed), "invalid evidence")
            last = index


def read(path):
    with path.open("rb") as f:
        raw = f.read(100001)
    require(len(raw) <= 100000, "file too large")
    return json.loads(raw)


def save(path, value):
    with path.open("x", encoding="ascii") as f:
        f.write(json.dumps(value, separators=(",", ":")) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["draw", "answer", "verify"])
    parser.add_argument("challenge", type=Path)
    parser.add_argument("response", type=Path, nargs="?")
    args = parser.parse_args()
    if (args.action == "draw") != (args.response is None):
        parser.error("draw takes a new challenge path; answer and verify need both paths")
    check_inputs()
    cases = list(parameters())
    if args.action == "draw":
        save(args.challenge, fresh())
        print("Retain this file. Do not accept a different challenge.")
        return
    sys.path.insert(0, str(SETUP))
    from check_lower_bounds import guaranteed
    draws = list(sequence(read(args.challenge)))
    if args.action == "answer":
        save(args.response, answer(cases, draws, guaranteed))
    verify(cases, draws, read(args.response), guaranteed)
    print("Checked 64 rows of 160 distinct hits for the supplied challenge.")


if __name__ == "__main__":
    main()

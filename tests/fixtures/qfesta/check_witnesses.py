"""An independent, reproducible sampling check for the two QFESTA norm searches.

Use Python integer arithmetic and the deterministic lower-bound predicate.
No native sampler, challenge data, acceptance counter or trial cutoff from C
is used. See the fixture README for the assumptions and error calculation.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from math import isqrt
from pathlib import Path
import secrets
import sys

if not __debug__:
    raise SystemExit("Use Python without -O")

HERE = Path(__file__).resolve().parent
SETUP = HERE.parents[2] / "schemes/qfesta-kem/constructions/qfesta-split-v1/setup"
sys.path.insert(0, str(SETUP))
from check_lower_bounds import guaranteed  # noqa: E402

RECEIPT = HERE / "norm-witnesses.json"
CASES = [*range(10, 18), *range(18, 33, 2), *range(36, 65, 4), *range(72, 129, 8)]
TRIALS = 65536
REQUIRED = 96
TAG = b"crucible/qfesta/norm-witness/v1"


class Draws:
    """Independent audit stream. Rejection from whole bytes gives uniform draws."""

    def __init__(self, seed, scale, degree):
        self.prefix = TAG + seed + bytes([scale, ord(degree)])
        self.index = 0
        self.pool = b""
        self.start = 0

    def below(self, bound):
        size = (bound.bit_length() + 7) // 8
        full = 1 << (8 * size)
        limit = full - full % bound
        while True:
            if self.start + size > len(self.pool):
                block = self.prefix + self.index.to_bytes(8, "big")
                self.pool = hashlib.shake_128(block).digest(8192)
                self.start = 0
                self.index += 1
            i = self.start
            self.start += size
            val = int.from_bytes(self.pool[i:i+size], "little")
            if val < limit:
                return val % bound


def count(job):
    seed, row, label = job
    t = row["scale"]
    x = 1 << (t+2)
    y = 1
    while y < (1 << t):
        y *= 3
    n, p = x**3, int(row["p"])
    d, large = x-y, x*x+x*y+y*y
    assert (n, d, large) == (1 << row["a"], int(row["D1"]), int(row["D2"]))
    assert p == 3 * row["f"] * n - 1 and p % 4 == 3
    degree = d if label == "d" else large
    value = 4 * degree * (n - degree)
    assert value % p
    height = value // p
    radius = isqrt(height)
    rng = Draws(seed, t, label)
    witnesses = 0
    for _ in range(TRIALS):
        z = rng.below(2*radius + 1) - radius
        other = isqrt(height - z*z)
        w = rng.below(2*other + 1) - other
        if guaranteed(value - p * (z*z + w*w)):
            witnesses += 1
    return {"scale": t, "degree": label, "witnesses": witnesses}


def plan():
    files = [Path(__file__), SETUP / "settings.json", SETUP / "check_lower_bounds.py"]
    return {
        "version": 1, "trials": TRIALS, "required": REQUIRED,
        "scales": CASES, "degrees": ["d", "D"],
        "sha256": {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
    }


def validate(data):
    assert data["plan"] == plan()
    assert len(bytes.fromhex(data["sample_id"])) == 64
    assert [(r["scale"], r["degree"]) for r in data["rows"]] == [
        (t, label) for t in CASES for label in ("d", "D")]
    for row in data["rows"]:
        n = row["witnesses"]
        assert type(n) is int and REQUIRED <= n <= TRIALS, row
    # Chernoff at mean <= 8, with the rational upper bound e < 2.719.
    # For any row the witness probability is <= twice norm success.
    assert TRIALS == 8*8192 and REQUIRED == 96
    assert 64 * 2**211 * 2719**88 < 12**96 * 1000**88
    low = min(data["rows"], key=lambda r: r["witnesses"])
    print("Verified", len(data["rows"]), "cases. Smallest witness count:", low)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--summary", action="store_true", help="verify the receipt only")
    mode.add_argument("--record", action="store_true",
                      help="start one fresh local run, refusing to replace a receipt")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("Use at least one worker")
    rows = json.loads((SETUP / "settings.json").read_bytes())
    assert [row["scale"] for row in rows] == CASES
    if args.record:
        with RECEIPT.open("x", encoding="utf-8") as f:
            data = {"plan": plan(), "sample_id": secrets.token_hex(64)}
            json.dump(data, f, indent=2)
            f.write("\n")
    else:
        data = json.loads(RECEIPT.read_bytes())
        assert data["plan"] == plan()
    if not args.summary:
        seed = bytes.fromhex(data["sample_id"])
        tasks = [(seed, row, label) for row in rows for label in ("d", "D")]
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            results = []
            for answer in pool.map(count, tasks):
                results.append(answer)
                print(len(results), answer, flush=True)
        if "rows" in data:
            assert data["rows"] == results
        else:
            # Keep the original sample id even if a run was interrupted or fails.
            data["rows"] = results
            pending = RECEIPT.with_suffix(".tmp")
            pending.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            pending.replace(RECEIPT)
    validate(data)


if __name__ == "__main__":
    main()

"""Verify the native response to each public, independently counted witness."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import io
import json
from math import isqrt
from pathlib import Path
import subprocess

from check_witnesses import Draws, RECEIPT, SETUP, TRIALS, guaranteed, validate

if not __debug__:
    raise SystemExit("Use Python without -O")


def encode(value, radius):
    # Supply an accepted result of Below(2*radius+1) without rejections.
    size = ((2*radius).bit_length()+7)//8
    return (value+radius).to_bytes(size, "big")


def replay(job):
    exe, seed, info, expected, quick = job
    scale, label = expected["scale"], expected["degree"]
    assert scale == info["scale"]
    n, p = 1 << info["a"], int(info["p"])
    r = int(info["D1" if label == "d" else "D2"])
    value = 4*r*(n-r)
    height = value//p
    radius = isqrt(height)
    rng = Draws(seed, scale, label)
    header = bytes([scale, ord(label)])
    tape = bytearray(header)
    pairs = []
    for i in range(TRIALS):
        z = rng.below(2*radius+1) - radius
        other = isqrt(height-z*z)
        w = rng.below(2*other+1) - other
        if not guaranteed(value - p*(z*z + w*w)):
            continue
        start = encode(z, radius) + encode(w, other)
        assert len(start) + 101 <= 160
        tape.append(len(start))
        tape.extend(start)
        tape.extend(hashlib.shake_128(b"witness-signs" + seed + header +
                                     i.to_bytes(4, "big")).digest(160-len(start)))
        pairs.append((z,w))
        if quick and len(pairs) == 4:
            break
    assert len(pairs) == (4 if quick else expected["witnesses"])
    raw = subprocess.check_output([exe], input=bytes(tape), timeout=120)
    result = io.BytesIO(raw)

    def scalar():
        v = result.read(49)
        assert len(v) == 49
        t = int.from_bytes(v, "big")
        assert t < n
        return t if t < n//2 else t-n

    accepted = 0
    for z,w in pairs:
        count = 0
        for _ in range(2):
            flag = result.read(1)
            assert flag in (b"\x00", b"\x01")
            if flag == b"\x01":
                count += 1
                a,b,c,d = [scalar() for _ in range(4)]
                assert (c,d) == (z,w)
                assert (2*a+d)**2+(2*b+c)**2+p*(c*c+d*d) == value
        # When the remainder is odd, swapping the first odd factor
        # interchanges the parities. Otherwise both choices work.
        assert count == (1 if (z+w) % 2 else 2), (scale, label, z, w, count)
        accepted += count
    assert not result.read()
    return {"scale":scale, "degree":label, "witnesses":len(pairs),
            "calls":2*len(pairs), "accepted":accepted,
            "reply_sha256":hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--quick", action="store_true", help="four witnesses per row")
    args = parser.parse_args()
    receipt = json.loads(RECEIPT.read_bytes())
    validate(receipt)
    settings = {row["scale"]: row for row in json.loads((SETUP/"settings.json").read_bytes())}
    seed = bytes.fromhex(receipt["sample_id"])
    jobs = [(args.driver.resolve(), seed, settings[row["scale"]], row, args.quick)
            for row in receipt["rows"]]
    if args.jobs == 1:
        rows = list(map(replay, jobs))
    else:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            rows = list(pool.map(replay, jobs))
    totals = {k:sum(row[k] for row in rows) for k in ("witnesses", "calls", "accepted")}
    totals.update(cases=len(rows), quick=args.quick, rows=rows)
    print(json.dumps(totals, separators=(",", ":")))


if __name__ == "__main__":
    main()

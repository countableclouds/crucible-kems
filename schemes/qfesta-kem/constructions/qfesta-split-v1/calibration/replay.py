"""Replay a public, deterministic sampler calibration. Never issue a challenge."""
from pathlib import Path
import csv
from fractions import Fraction
import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
IMP = HERE.parents[4] / "implementations"


def verify():
    if not __debug__:
        raise SystemExit("Assertions required")
    plan = json.loads((HERE / "plan.json").read_text())
    raw = (HERE / "results.csv").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "0704b6921b7d4109cedf86d1e66aa9041325a36c0358d1e7427564fa13ab4c5b"
    assert hashlib.sha256((HERE / "plan.json").read_bytes()).hexdigest() == \
        "3e4ae613c3f052e39aea75bf0b2504d8f04fb6eb7e2a6046b78f78d4a21fda57"
    for name in ("audit.c", "qfesta_norm.h", "qfesta_coins.h", "qfesta_tables.h"):
        file = HERE / name if name == "audit.c" else IMP / name
        assert hashlib.sha256(file.read_bytes()).hexdigest() == plan["inputs"][name]
    rows = list(csv.DictReader(raw.decode().splitlines()))
    assert len(rows) == 64
    assert [(int(r["scale"]), r["degree"]) for r in rows] == [
        (t, r) for t in plan["settings"] for r in plan["degrees"]]
    assert all(int(r["trials"]) == plan["samples"] and
               plan["min_acceptances"] <= int(r["accepted"]) <= plan["samples"] for r in rows)
    assert plan["samples"] * Fraction(plan["min_probability"]) == 8
    assert min(int(r["accepted"]) for r in rows) == 547
    assert sum(int(r["accepted"]) for r in rows) == 195902
    seed = bytes.fromhex((HERE / "public-seed.hex").read_text())
    assert len(seed) == 64
    return seed, raw


if __name__ == "__main__":
    seed, expected = verify()
    if sys.argv[1:] != ["--summary"]:
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "audit"
            flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "libcrypto"], text=True)
            subprocess.run([os.getenv("CC", "cc"), "-O3", "-std=c11", "-I", str(IMP),
                            str(HERE / "audit.c"), *shlex.split(flags), "-o", str(binary)], check=True)
            actual = subprocess.check_output([str(binary)], input=seed)
            if actual != expected:
                raise SystemExit("Native calibration differs from the supplied result")
            print("Replayed all trial counts and byte-stream positions.")
    print("64 rows, 8,388,608 trials, 195,902 accepted. Minimum 547 of 131,072.")

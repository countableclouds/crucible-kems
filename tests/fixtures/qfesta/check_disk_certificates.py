"""Replay the two supplemental certificates from files or a compiled generator."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from verify_disk import verify

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path, help="directory with the original settings and predicate")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--directory", type=Path, help="existing witness files")
    group.add_argument("--generator", type=Path, help="compiled certify_disk.cpp")
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    result = json.loads((HERE / "disk-bounds.json").read_text())
    assert result["inputs"] == {path.name: digest(path) for path in (
        args.setup/"settings.json", args.setup/"check_lower_bounds.py",
        HERE/"verify_disk.py", HERE/"certify_disk.cpp")}
    rows = result["certificates"]
    assert [(x["scale"], x["degree"]) for x in rows] == [(22,"D"), (44,"d")]
    settings = json.loads((args.setup/"settings.json").read_bytes())
    for expected in rows:
        scale, label = expected["scale"], expected["degree"]
        name = f"disk-{scale}-{label}.bin"
        with tempfile.TemporaryDirectory() as tmp:
            if args.generator:
                file = Path(tmp) / name
                row, = [s for s in settings if s["scale"] == scale]
                r = row["D1" if label == "d" else "D2"]
                with file.open("xb") as stream:
                    subprocess.run([args.generator.resolve(), row["p"], str(row["a"]),
                                    r, "3000000000"], stdout=stream, check=True)
            else:
                file = args.directory / name
            assert file.stat().st_size == expected["bytes"]
            assert digest(file) == expected["sha256"]
            checked = verify(args.setup, scale, label, file, args.jobs)
            assert checked == expected
            print(name, "verified units", checked["bound_units"], "of 2^64", flush=True)


if __name__ == "__main__":
    main()

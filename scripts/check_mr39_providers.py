#!/usr/bin/env python3
"""Check deterministic MR39 revision-four conformance and the opt-in byte codec."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from crucible_schemes import benchmark, catalogue as c, implementations

TRANSCRIPT = "5cf5170fbdf6b5d83593265d2722cd4670639566f3144a867e5512a3582b72e8"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dependency", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sanitizers", choices=("none", "undefined", "address,undefined"), default="none")
    args = parser.parse_args()
    definition = c.construction("mr39", "mr39-ladder-v1")
    src = ROOT / "implementations"
    tests = ROOT / "tests/fixtures/mr39"
    args.output.mkdir(parents=True, exist_ok=False)
    flags = ["-std=c11", "-O3", "-Wall", "-Wextra", "-Werror"]
    if args.sanitizers != "none":
        flags += ["-fsanitize=" + args.sanitizers, "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
    cc = os.environ.get("CC", "cc")
    result = {"format": "crucible-mr39-codec-check-v1", "checker_sha256": digest(__file__),
              "compiler": subprocess.check_output([cc, "--version"], text=True).splitlines()[0],
              "flags": flags, "providers": {}, "openssl_sha256": c.read(args.dependency)["library_sha256"],
              "fixtures": {name: digest(tests / name) for name in ("conformance.c", "byte_codec.c")}}
    with TemporaryDirectory(dir=args.output) as scratch:
        for name in ("native-v1", "byte-codec-v1"):
            provider = implementations.select(definition, name)
            includes, libraries, _ = benchmark.dependency_inputs(
                args.dependency, definition["configurations"][0], provider["backend"])
            cmd = [cc, *flags, "-I", ROOT / "crucible_schemes/native_v3", "-I", src]
            for directory in includes:
                cmd += ["-I", directory]
            binary = Path(scratch) / name
            subprocess.run([*cmd, "-DRAND_bytes=mr39_test_random", ROOT / provider["backend"]["adapter"],
                            src / "mr39_gabidulin.c", tests / "conformance.c", *libraries, "-o", binary], check=True)
            actual = subprocess.check_output([binary], text=True).strip()
            if actual != TRANSCRIPT:
                raise ValueError(f"MR39 transcript mismatch for {name}")
            result["providers"][name] = {"sha256": c.digest(provider), "transcript": actual,
                                        "test_binary_sha256": digest(binary)}
        binary = Path(scratch) / "codec"
        subprocess.run([*cmd, src / "mr39_gabidulin.c", tests / "byte_codec.c",
                        *libraries, "-o", binary], check=True)
        result["codec"] = subprocess.check_output([binary], text=True).strip()
        result["codec_binary_sha256"] = digest(binary)
    (args.output / "record.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()

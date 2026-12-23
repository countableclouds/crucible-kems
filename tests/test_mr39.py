"""Compile the native adapter and compare all four wire outputs to revision 4."""
from fractions import Fraction
import os
import random
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

from crucible_schemes import catalogue, materialize

ROOT = catalogue.ROOT
TRANSCRIPT = "5cf5170fbdf6b5d83593265d2722cd4670639566f3144a867e5512a3582b72e8"


class MR39Tests(unittest.TestCase):
    def test_candidate_codec(self):
        self.check_candidate([])

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux sanitizer build")
    def test_sanitized_candidate_codec(self):
        self.check_candidate(["-O1", "-g", "-fsanitize=address,undefined",
                              "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"])

    def check_candidate(self, extra_flags):
        from crucible_schemes import implementations

        d = catalogue.construction("mr39", "mr39-ladder-v1")
        self.assertEqual(implementations.select(d)["id"], "native-v1")
        implementations.select(d, "byte-codec-v1")
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "libcrypto"], text=True)
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "codec"
            subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", *extra_flags,
                            "-I", ROOT / "crucible_schemes/native_v3", "-I", ROOT / "implementations",
                            ROOT / "implementations/mr39_gabidulin.c", ROOT / "tests/fixtures/mr39/byte_codec.c",
                            *shlex.split(flags), "-o", binary], check=True, timeout=90)
            result = subprocess.check_output([binary], text=True, timeout=90)
            self.assertEqual(result.strip(), "26880 widths, 8192 field values")
            package = Path(directory) / "candidate"
            materialize.prepare(d, d["configurations"][0], package, implementation="byte-codec-v1")
            check = Path(directory) / "transcript"
            subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            *extra_flags, "-DRAND_bytes=mr39_test_random",
                            "-I", ROOT / "crucible_schemes/native_v3", "-I", package,
                            package / "adapter.c", package / "mr39_gabidulin.c",
                            ROOT / "tests/fixtures/mr39/conformance.c", *shlex.split(flags),
                            "-o", check], check=True, timeout=90)
            self.assertEqual(subprocess.check_output([check], text=True, timeout=90).strip(), TRANSCRIPT)

    def test_revision_four_transcript(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            definition = catalogue.construction("mr39")
            package = tmp / "package"
            materialize.prepare(definition, definition["configurations"][0], package)
            flags = subprocess.check_output(
                ["pkg-config", "--cflags", "--libs", "libcrypto"], text=True)
            binary = tmp / "conformance"
            subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-DRAND_bytes=mr39_test_random", "-I", str(ROOT / "evaluation/kemkit"),
                            "-I", str(package), str(package / "adapter.c"), str(package / "mr39_gabidulin.c"),
                            str(ROOT / "tests/fixtures/mr39/conformance.c"), *shlex.split(flags),
                            "-o", str(binary)], check=True)
            self.assertEqual(subprocess.check_output([binary], text=True).strip(), TRANSCRIPT)

    def test_decoding_radius(self):
        """Independent field encoder and received words at every admissible rank."""
        modulus = (1 << 39) ^ (1 << 4) ^ 1

        def reduce_polynomial(value, divisor=modulus):
            while value.bit_length() >= divisor.bit_length():
                value ^= divisor << (value.bit_length()-divisor.bit_length())
            return value

        def product(a, b):
            # Carryless polynomial product, then long division.
            raw = 0
            for i in range(b.bit_length()):
                if (b >> i) & 1:
                    raw ^= a << i
            return reduce_polynomial(raw)

        # Rabin irreducibility test. The prime divisors of 39 are 3 and 13.
        u = 2
        for j in range(1, 40):
            u = product(u,u)
            if j in (3, 13):
                a, b = modulus, u ^ 2
                while b:
                    a, b = b, reduce_polynomial(a,b)
                self.assertEqual(a, 1)
        self.assertEqual(u, 2)

        def encode(message, point):
            answer = 0
            for coefficient in message:
                answer ^= product(coefficient, point)
                point = product(point, point)
            return answer

        def rank(columns):
            pivots = {}
            for col in columns:
                while col and col.bit_length() in pivots:
                    col ^= pivots[col.bit_length()]
                if col:
                    pivots[col.bit_length()] = col
            return len(pivots)

        rng = random.Random(390716)
        mask = (1 << 39)-1
        vectors = []
        for target in range(17):
            # The dense case changes at least 38 bits in each of 39
            # positions, while leaving the error rank exactly 'target'.
            sparse = [1 << i if i < target else 0 for i in range(39)]
            dense = [mask ^ (1 << (i % target)) if target else 0 for i in range(39)]
            basis = []
            while len(basis) < target:
                c = rng.getrandbits(39)
                if rank([*basis, c]) > len(basis):
                    basis.append(c)
            mixed = basis.copy()
            while len(mixed) < 39:
                c = 0
                for value in basis:
                    if rng.getrandbits(1):
                        c ^= value
                mixed.append(c)
            rng.shuffle(mixed)
            for message, errors in [
                ([0]*7, dense),
                ([mask]*7, sparse),
                ([1 << (6*i) for i in range(7)], mixed),
                ([rng.getrandbits(39) for _ in range(7)], dense),
            ]:
                self.assertEqual(rank(errors), target)
                received = [encode(message, 1 << i) ^ errors[i] for i in range(39)]
                vectors.append(" ".join(map(str, message + received)))
        self.assertEqual(len(vectors), 68)
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "decode"
            src = ROOT / "implementations"
            subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-I", str(src), str(src / "mr39_gabidulin.c"),
                            str(ROOT / "tests/fixtures/mr39/decoding.c"), "-o", str(binary)],
                           check=True, timeout=90)
            subprocess.run([binary], text=True, input="\n".join([str(len(vectors)), *vectors, ""]),
                           check=True, timeout=90)

    def test_parameters_and_abort_bound(self):
        configurations = catalogue.construction("mr39")["configurations"]
        dimensions = [row["parameters"]["m"] for row in configurations]
        self.assertEqual(dimensions, [9,11,14,18,23,30,39,50,64,81])
        caps = [26,20,15,11,8,6,5,4,3,2]
        for m, cap in zip(dimensions, caps):
            def bound(attempts):
                return 80 * sum(Fraction(1, 2**(attempts*(m-j))) for j in range(4))

            self.assertLess(bound(cap), Fraction(1, 2**149))
            self.assertGreaterEqual(bound(cap - 1), Fraction(1, 2**149))
        # Minimal full-length square Gabidulin parameters for this profile.
        self.assertEqual(next(n for n in range(33,40) if n*(n-32) >= 256), 39)

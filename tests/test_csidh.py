"""Check the materialized CSIDH adapter against a separate full-point oracle."""
import hashlib
import json
import math
from fractions import Fraction
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

from crucible_schemes import catalogue, materialize, shared_dependencies

ROOT = catalogue.ROOT
FIXTURES = ROOT / "tests" / "fixtures" / "csidh"


class CsidhTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.definition = catalogue.construction("csidh-kem")
        cls.vectors = json.loads((FIXTURES / "vectors.json").read_text())

    def test_exact_parameter_domain_and_route(self):
        d = self.definition
        self.assertEqual([v["n"] for v in self.vectors], list(range(11, 75)))
        self.assertEqual([row["parameters"] for row in d["configurations"]],
                         [{"n": n} for n in range(11, 75)])
        self.assertEqual(shared_dependencies.required(d["scheme"], "native"), "openssl")
        route_path = ROOT / "schemes" / d["scheme"] / "constructions" / d["release"] / "stages.json"
        route = catalogue.read(route_path)["stages"]
        self.assertEqual([row["stage"] for row in route], list(range(1, 65)))
        self.assertEqual([catalogue.select(d, configuration=row["configuration"])["parameters"]["n"]
                          for row in route], list(range(11, 75)))
        for n in [None, True, 10, 75, 11.0, "11"]:
            with self.subTest(n=n), self.assertRaises(ValueError):
                catalogue.select(d, parameters={"n": n})

    def test_bounded_sampling_inequalities(self):
        # See schemes/csidh-kem/CORRECTNESS.md. Use no floating-point rounding.
        odd_primes = [q for q in range(3, 1100, 2)
                      if all(q % d for d in range(2, math.isqrt(q)+1))]
        delta = Fraction(1, 2**130)
        for v in self.vectors:
            n, p = v["n"], int(v["p"], 16)
            factors = odd_primes[:n-1]+[v["last_prime"]]
            self.assertIn(v["last_prime"], odd_primes[n-1:])
            m = math.prod(factors)
            self.assertEqual(4*m-1, p)
            self.assertEqual(p % 8, 3)
            width = (p.bit_length()+7)//8
            self.assertLess(Fraction(p, 4*256**(width+16)), delta)
            missing = math.prod(Fraction(2*q-1, q) for q in factors)
            miss = Fraction(3, p)+Fraction(p+1, p)*Fraction(4*(math.isqrt(p)+1), m)*missing+delta
            self.assertLess(miss, Fraction(1, 64))
            self.assertGreater(Fraction(p+1, 3*p)-delta, Fraction(1, 4))
            self.assertGreaterEqual(11 + 12*n + 1, 144)
        self.assertLess(Fraction(7, 8)**64, Fraction(1, 2**12))
        total = 148*Fraction(3, 256)**32 + Fraction(2, 2**384) + Fraction(4, 2**288)
        self.assertLess(total, Fraction(1, 2**198))

    def test_native_vectors_and_failure_paths(self):
        self._check_native(self.vectors, ["-O2"])

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux sanitizer build")
    def test_sanitized_boundaries(self):
        # Smallest, largest-degree and widest field. Exercise the same
        # failure paths as the ordinary build with memory and UB checks.
        cases = [self.vectors[0], max(self.vectors, key=lambda v: v["last_prime"]), self.vectors[-1]]
        self._check_native(cases, ["-O1", "-g", "-fno-omit-frame-pointer",
                                   "-fsanitize=address,undefined", "-fno-sanitize-recover=all"])

    def _check_native(self, cases, opts):
        # The harness exercises exact decoder errors, bounded retry and RNG
        # failures in addition to comparing the four serialized outputs.
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "libcrypto"], text=True)
            package = tmp / "package"
            materialize.prepare(self.definition, self.definition["configurations"][0], package)
            binary = tmp / "conformance"
            subprocess.run([os.getenv("CC", "cc"), "-std=c11", *opts, "-Wall", "-Wextra", "-Werror",
                            "-DRAND_priv_bytes=csidh_test_random", "-I", str(ROOT / "evaluation/kemkit"),
                            str(package / "adapter.c"), str(FIXTURES / "conformance.c"),
                            *shlex.split(flags), "-o", str(binary)], check=True, timeout=60)
            for v in cases:
                with self.subTest(n=v["n"]):
                    row = catalogue.select(self.definition, parameters={"n": v["n"]})
                    width = (int(v["p"], 16).bit_length()+7)//8
                    self.assertEqual(row["sizes"], {"public_key": width, "private_key": v["n"]+width,
                                                     "ciphertext": width, "shared_secret": 32})
                    self.assertEqual(row["setup"]["delivery_bytes"], 0)
                    self.assertTrue(v["sk"].endswith(v["pk"]))
                    self.assertEqual(len(bytes.fromhex(v["sk"])), v["n"] + width)
                    expected = [hashlib.sha256(bytes.fromhex(v[k])).hexdigest()
                                for k in ("pk", "sk", "ct", "key")]
                    transcript = subprocess.check_output([str(binary), str(v["n"]), v["p"][2:]],
                                                         text=True, timeout=30)
                    self.assertEqual(transcript.splitlines(), expected)

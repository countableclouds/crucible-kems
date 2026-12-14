"""QFESTA Split. Keep public data, the tentative website route and native bytes in sync."""
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

from crucible_schemes import catalogue, materialize, publication, shared_dependencies

ROOT = catalogue.ROOT
FIXTURES = ROOT / "tests/fixtures/qfesta"
FAMILY = ROOT / "schemes/qfesta-kem"
RELEASE = FAMILY / "constructions/qfesta-split-v1"
SETUP = RELEASE / "setup"
SCALES = [*range(10, 18), *range(18, 33, 2), *range(36, 65, 4), *range(72, 129, 8)]


class QfestaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.definition = catalogue.construction("qfesta-kem")
        cls.table = catalogue.read(SETUP / "settings.json")

    def test_complete_route_and_application_identity(self):
        definition = self.definition
        self.assertEqual(shared_dependencies.required(definition["scheme"], "native"), "openssl")
        stages = catalogue.read(RELEASE / "stages.json")["stages"]
        self.assertEqual([s["stage"] for s in stages], list(range(1, 33)))
        self.assertEqual([s["configuration"] for s in stages],
                         [d["id"] for d in definition["configurations"]])
        self.assertEqual([d["parameters"] for d in definition["configurations"]],
                         [{"scale": s} for s in SCALES])
        entry = catalogue.read(RELEASE / "website-binding.json")
        registered = [row for row in publication.registry() if row["scheme"] == "qfesta-kem"]
        self.assertEqual(registered, [entry])
        binding = publication.resolve(registered[0])
        self.assertEqual(catalogue.digest(binding),
                         "4b4a2f5b40d69bc1eaa8e39d049cc38a935e952806f49b78304e923d4c67a302")
        self.assertEqual([r["profile_id"] for r in binding["profiles"]], [f"qfesta-t{s}" for s in SCALES])
        for s in (9, 19, 34, 68, 129, None, True, "10", 10.0):
            with self.subTest(scale=s), self.assertRaises(ValueError):
                catalogue.select(definition, parameters={"scale": s})

    def test_setup_equations_and_record_sizes(self):
        self.assertEqual([p["scale"] for p in self.table], SCALES)
        self.assertEqual(hashlib.sha256((SETUP / "settings.json").read_bytes()).hexdigest(),
                         "f76dfe5abf5e2c2f1fe62bf589e47ae6888d02f5ab95e935e38dc2b686019000")
        subprocess.run([sys.executable, "-B", str(SETUP / "compile_tables.py")], check=True)
        for param, row in zip(self.table, self.definition["configurations"], strict=True):
            t, f, p = param["scale"], param["f"], int(param["p"])
            e, b = param["a"], param["b1"]
            x, y, N = 2**(t+2), 3**b, 2**e
            d, D = int(param["D1"]), int(param["D2"])
            self.assertEqual((e, 2*b, 3*f*N-1, math.gcd(f, 6)), (3*t+6, param["b2"], p, 1))
            self.assertLess(y//3, 2**t)
            self.assertGreaterEqual(y, 2**t)
            self.assertEqual((d, D, d*D + y**3), (x-y, x*x+x*y+y*y, N))
            self.assertGreater(min(d*(N-d), D*(N-D)), p)
            self.assertGreater(p, 4*max(N, d*d))
            self.assertEqual({d % 4, (N-d) % 4}, {1, 3})
            self.assertEqual(math.gcd(3, (p*p-1)//3), 1)
            field, scalar = (p.bit_length()+7)//8, (e+7)//8
            record = 2*field + 3*scalar
            self.assertEqual(row["sizes"], {"public_key": 8+record, "ciphertext": 8+2*record,
                                             "private_key": 65+scalar+6*field+record, "shared_secret": 49})
            raw = json.dumps(param, sort_keys=True, separators=(",", ":")).encode()
            self.assertEqual(row["setup"]["public_row_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual((row["setup"]["public_row_bytes"], row["setup"]["delivery_bytes"]),
                             (len(raw), 0))

    def test_order_eight_stack(self):
        """Every possible prefix length of theta_segment, including early stops."""
        maximum = max(row["a"] for row in self.table)
        self.assertEqual(maximum, 390)
        peak, steps = 0, 0
        for exponent in range(2, maximum+1):
            # At entry the gluing image has already consumed one step.
            # Track the source shift independently of the stored order.
            length = 1
            stack = [(exponent-1, 0)]
            while stack[0][0] >= 3:
                while stack[-1][0] > 3:
                    order, shift = stack[-1]
                    m = (order-2)//2
                    stack.append((order-m, shift+m))
                    # In the redirected path the same power must be
                    # taken before applying the prefix of the quotient.
                    self.assertEqual(exponent-length-order+m, shift+m)
                    self.assertTrue(1 <= shift+m < exponent)
                self.assertEqual(stack[-1], (3, exponent-length-3))
                peak = max(peak, len(stack))
                length += 1
                steps += 1
                # A product here consumes precisely 'length' bits.
                self.assertGreaterEqual(exponent-length, 2)
                if len(stack) > 1:
                    stack.pop()
                stack = [(order-1, shift) for order, shift in stack]
                self.assertTrue(all(order == exponent-length-shift and order >= 2
                                    for order, shift in stack))
            if exponent > 2:
                self.assertEqual(stack, [(2, 0)])
                length += 1
            self.assertEqual(length+1, exponent)
        self.assertEqual((peak, steps), (10, 75078))

    def test_disk_certificates(self):
        evidence = catalogue.read(FIXTURES / "disk-bounds.json")
        inputs = [SETUP / "settings.json", SETUP / "check_lower_bounds.py",
                  FIXTURES / "verify_disk.py", FIXTURES / "certify_disk.cpp"]
        self.assertEqual(evidence["inputs"], {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                                              for f in inputs})
        original = catalogue.read(SETUP / "lower-bounds.json")["certificates"]
        seen = {(c["scale"], c["degree"]) for c in original}
        self.assertEqual(len(seen), 28)
        extra = catalogue.read(FIXTURES / "extended-bounds.json")
        self.assertEqual(extra["inputs"], evidence["inputs"])
        self.assertEqual(extra["certificates"][0]["positive_or_zero_pairs"], 63_547_127)
        for c in evidence["certificates"] + extra["certificates"]:
            key = c["scale"], c["degree"]
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertEqual(c["unit_denominator"], 1 << 64)
            self.assertGreaterEqual(c["bound_units"], 1 << 50)
            self.assertLessEqual(c["bound_units"], 1 << 64)
            self.assertRegex(c["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(seen, {(t, degree) for degree, last in [("d", 48), ("D", 22)]
                                for t in SCALES if t <= last})

    def test_disk_weights_and_encoding(self):
        unit = 1 << 64
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "points.bin"

            def check(scale, raw):
                data.write_bytes(raw)
                return json.loads(subprocess.check_output(
                    [sys.executable, "-B", str(FIXTURES / "verify_disk.py"),
                     str(SETUP), str(scale), "d", str(data)], stderr=subprocess.PIPE))

            # At t=10 the four sign choices for (6,1) have weight 1/(13*7)
            # in one order and 1/(13*13) in the other. Credit half of each.
            # (3,0) has only two sign choices per order.
            first = check(10, bytes([2,0,0,0,1,0]))
            self.assertEqual(first["signed_pairs"], 12)
            self.assertEqual(first["bound_units"],
                             2*unit//91 + 2*unit//169 + 2*(unit//169))
            # At t=11 the even residual for (12,10) admits both orientations.
            even = check(11, bytes([0]*5 + [11,0]))
            self.assertEqual(even["signed_pairs"], 8)
            self.assertEqual(even["bound_units"], 4*unit//(35*27) + 4*unit//(35*29))
            # Empty, no mass, incomplete integer or row, noncanonical integer,
            # out-of-disk, failed predicate, and an extra row below the origin.
            for raw in (b"", b"\0", b"\x82\0", b"\x02", b"\x82\x00\x00",
                        b"\x05\0", b"\x01\0", b"\x02" + b"\0"*7):
                with self.subTest(raw=raw), self.assertRaises(subprocess.CalledProcessError):
                    check(10, raw)

    def test_norm_evidence(self):
        receipt = FIXTURES / "norm-witnesses.json"
        self.assertEqual(hashlib.sha256(receipt.read_bytes()).hexdigest(),
                         "79dd705d5912987d4c898b20a6bf6bd3a5df63c5aaea1762b5cfbc72f01a9217")
        subprocess.run([sys.executable, "-B", str(FIXTURES / "check_witnesses.py"),
                        "--summary"], check=True, capture_output=True, text=True)
        rows = json.loads(receipt.read_bytes())["rows"]
        self.assertEqual(sum(r["witnesses"] for r in rows), 162812)
        self.assertEqual(min(r["witnesses"] for r in rows), 488)

    def test_conditional_budget(self):
        # Conditional on the two trial probabilities, the geometric premises
        # and ideal tapes. 8/3 < exp(1) so exp(-128) < (3/8)^128.
        self.assertEqual(2**21 * Fraction(1, 2**14), 128)
        calls = 2 * (2**21 * 2) + 8 * 1024 * 2 + 3 * 81
        self.assertLess(calls, 2**25)
        self.assertLessEqual(max(3*r["b1"] for r in self.table), 3*81)
        total = 2*Fraction(3, 8)**128 + 8*Fraction(3, 4)**1024 + Fraction(2**25, 2**256)
        self.assertLess(total, Fraction(1, 2**128))

    def build_and_check(self, directory, flags, vectors):
        out = Path(directory)
        crypto = shlex.split(subprocess.check_output(
            ["pkg-config", "--cflags", "--libs", "libcrypto"], text=True))
        command = [os.getenv("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                   *flags, "-I", str(ROOT / "evaluation/kemkit")]
        pkg = out / "package"
        materialize.prepare(self.definition, self.definition["configurations"][0], pkg)
        abi = out / "conformance"
        subprocess.run([*command, str(pkg / "adapter.c"), str(FIXTURES / "conformance.c"),
                        *crypto, "-o", str(abi)], check=True, timeout=120)
        subprocess.run([str(abi)], check=True, timeout=120)
        # Exercise the same sampler as the adapter, using public pairs.
        # The full 162,812-witness replay is a separate research check.
        driver = out / "norm"
        subprocess.run([*command, "-Wno-unused-function", "-I", str(ROOT / "implementations"),
                        str(FIXTURES / "norm_driver.c"), *crypto, "-o", str(driver)],
                       check=True, timeout=120)
        trial = subprocess.check_output([sys.executable, "-B", str(FIXTURES / "replay_witnesses.py"),
                                         str(driver), "--quick"], timeout=120, text=True)
        summary = json.loads(trial.splitlines()[-1])
        self.assertEqual((summary["cases"], summary["witnesses"], summary["calls"]),
                         (64, 256, 512))
        if vectors:
            executable = out / "kat"
            subprocess.run([*command, str(FIXTURES / "kat_driver.c"),
                            *crypto, "-o", str(executable)], check=True, timeout=120)
            data = subprocess.check_output([sys.executable, "-B", str(FIXTURES / "kat.py"), str(executable)],
                                           timeout=180)
            self.assertEqual([x["scale"] for x in json.loads(data)], SCALES)

    def test_native_byte_interface_and_all_transcripts(self):
        with tempfile.TemporaryDirectory() as folder:
            self.build_and_check(folder, ["-O2"], True)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux sanitizer build")
    def test_sanitized_byte_interface(self):
        with tempfile.TemporaryDirectory() as folder:
            self.build_and_check(folder, ["-O1", "-g", "-fsanitize=address,undefined",
                                          "-fno-sanitize-recover=all", "-fno-omit-frame-pointer",
                                          "-fno-pie", "-no-pie"], False)


if __name__ == "__main__":
    unittest.main()

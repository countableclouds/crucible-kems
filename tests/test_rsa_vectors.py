"""The public conformance inputs are complete without the research archive."""
import hashlib
import json
import math
from pathlib import Path
import unittest

from crucible_schemes import catalogue as c

ROOT = Path(__file__).resolve().parents[1]
VECTORS = ROOT / "tests/fixtures/rsa-kem-v5"


class RSAVectorsTests(unittest.TestCase):
    def test_fixture_hashes_and_rfc_notice_are_preserved(self):
        provenance = c.read(VECTORS / "provenance.json")
        for entry in provenance["outputs"]:
            self.assertEqual(hashlib.sha256((VECTORS / entry["path"]).read_bytes()).hexdigest(), entry["sha256"])
        self.assertIn("IETF Trust", (VECTORS / "rfc9690-LICENSE.txt").read_text())

    def test_every_published_candidate_tuple_has_a_consistent_public_test_key(self):
        data = c.read(VECTORS / "cases.json")
        self.assertEqual(data["format"], "crucible-rsa-v5-conformance-vectors-v1")
        configurations = c.construction("rsa-kem", "5")["configurations"]
        self.assertEqual(len(data["cases"]), len(configurations))
        self.assertEqual([r["stage"] for r in data["cases"]], list(range(1, len(configurations) + 1)))
        for case, config in zip(data["cases"], configurations):
            p, q, d = (int(case[name], 16) for name in ("p", "q", "d"))
            bits = config["parameters"]["modulus_bits"]
            self.assertEqual(case["modulus_bits"], bits)
            self.assertEqual((p * q).bit_length(), bits)
            self.assertEqual((65537 * d) % math.lcm(p - 1, q - 1), 1)
            self.assertEqual(pow(pow(17, 65537, p * q), d, p * q), 17)


if __name__ == "__main__":
    unittest.main()

"""Public conformance oracle regression checks; no solver or private archive."""
import ast
import hashlib
from pathlib import Path
import unittest

from crucible_schemes import catalogue as c, ntru_oracle as ref


class NTRUOracleTests(unittest.TestCase):
    def test_extracted_arithmetic_matches_the_pinned_original_functions(self):
        # Fingerprint computed from the unchanged original source before extraction.
        # Hash the original function text, excluding the module provenance note.
        # ast.dump formatting/empty fields differ between supported Python versions.
        source = Path(ref.__file__).read_text()
        tree = ast.parse(source)
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
        self.assertEqual([node.name for node in functions], [
            "center", "multiply", "encode", "encoded_length", "decode", "small_encode",
            "small_decode", "hash_prefix", "hide", "decapsulate"])
        fingerprint = "\n".join(ast.get_source_segment(source, node) for node in functions)
        self.assertEqual(hashlib.sha256(fingerprint.encode()).hexdigest(),
                         "006e39b8192ef9edca7a3f3a3ee37493f5803d266810478f28fefc7355616c77")
        self.assertFalse(hasattr(ref, "recover_low_tier"))

    def test_encoding_vectors_preserve_the_original_bytes(self):
        cases = ((5, 79, 4, "923e19735bf23723748a65c64f53febd9fe16126150ffdf2fad25afd05136f62"),
                 (137, 1237, 176, "163d338823f72647a3261a9a2cc7e140376ba5418fbea808920167144071dd51"),
                 (653, 4621, 994, "793916059d1332bbba80fa72efd8e868c6945e19a0b15a1d464a06abe145ad2b"))
        for p, q, size, digest in cases:
            with self.subTest(p=p, q=q):
                values = [(17 * i * i + 3 * i + 1) % q for i in range(p)]
                encoded = ref.encode(values, [q] * p)
                self.assertEqual(len(encoded), size)
                self.assertEqual(hashlib.sha256(encoded).hexdigest(), digest)
                self.assertEqual(ref.decode(encoded, [q] * p), values)

    def test_explicit_operation_and_rejection_vectors(self):
        # Deterministic algebraic fixture from the original oracle, not sampled
        # scheme keys or a correctness/distribution claim for the construction.
        pk = bytes.fromhex("462ace5b")
        sk = bytes.fromhex("56015601462ace5b910141dbc1f71389394b2e99df74a40859407592430fe84a5991cd00ab4d91f57379")
        ct = bytes.fromhex("41616dc0e5094807c25ca5f8cd43a4c0e03ed1c6754f1dae8c34a108335ea4df97b9a2")
        ss = bytes.fromhex("538e3010ccbce92b64a0df1bee15d05d66586f802ed400d5a1458afec5ebcb85")
        self.assertEqual(ref.hide(5, 79, 3, pk, [1, -1, 1, 0, 0]), (ct, ss))
        self.assertEqual(ref.decapsulate(5, 79, 3, sk, ct), ss)
        bad = ct[:-1] + bytes([ct[-1] ^ 1])
        self.assertEqual(ref.decapsulate(5, 79, 3, sk, bad).hex(),
                         "8d0bed92e72053423e6f8cad9cea95da8cace4e83821409c5b0669ba587b08cb")
        with self.assertRaisesRegex(ValueError, "Invalid key/ciphertext size"):
            ref.decapsulate(5, 79, 3, sk[:-1], ct)

    def test_catalogue_encodings_match_every_research_tuple(self):
        for config in c.construction("sntrup", "3")["configurations"]:
            p, q = (config["parameters"][key] for key in ("p", "q"))
            pk = ref.encoded_length(p, q)
            small = (p + 3) // 4
            with self.subTest(configuration=config["id"]):
                self.assertEqual(config["sizes"]["public_key"], pk)
                self.assertEqual(config["sizes"]["private_key"], 3 * small + pk + 32)
                self.assertEqual(config["sizes"]["ciphertext"], ref.encoded_length(p, (q + 2) // 3) + 32)
                values = [(-1, 0, 1)[i % 3] for i in range(p)]
                self.assertEqual(ref.small_decode(ref.small_encode(values), p), values)


if __name__ == "__main__":
    unittest.main()

import copy
import unittest
from crucible_schemes import catalogue as c


class CatalogueTests(unittest.TestCase):
    def test_all_registered_constructions_validate(self):
        rows = c.validate_all()
        self.assertEqual(len(rows), 16)
        self.assertEqual(sum(x["configurations"] for x in rows), 463)

    def test_natural_sntrup_candidate_preserves_current_and_all_existing_ids(self):
        from math import comb
        self.assertEqual(c.construction("sntrup")["release"], "3")
        candidate = c.construction("sntrup", "4")
        self.assertEqual(len(candidate["configurations"]), 18)
        params = [r['parameters'] for r in candidate['configurations']]
        self.assertEqual((params[0]['p'],params[0]['q'],params[0]['w']), (5,79,2))
        self.assertEqual((params[-1]['p'],params[-1]['q'],params[-1]['w']), (653,4621,288))
        self.assertEqual(comb(params[0]['p'],params[0]['w'])*2**params[0]['w'], 40)
        for row in params:
            p,q,w = (row[k] for k in ('p','q','w'))
            self.assertEqual(w, max(1, 288*p//653))
            self.assertEqual((p % 4, q % 6), (1,1))
            self.assertTrue(16*w+1 <= q <= 16*p)
        self.assertTrue(set(r['id'] for r in candidate['configurations']).isdisjoint(
            r['id'] for r in c.construction('sntrup', '3')['configurations']))

    def test_rsa_native_candidate_preserves_published_default(self):
        self.assertEqual(c.construction("rsa-kem")["release"], "4")
        candidate = c.construction("rsa-kem", "5")
        self.assertEqual(len(candidate["configurations"]), 50)
        for configuration in candidate["configurations"]:
            bits = configuration["parameters"]["modulus_bits"]
            self.assertEqual(configuration["parameters"]["public_exponent"], 65537)
            self.assertEqual(configuration["sizes"]["public_key"], (bits + 7) // 8 + 3)
            self.assertEqual(configuration["sizes"]["ciphertext"], (bits + 7) // 8)
            self.assertIn("rsa-v5-private-v1", configuration["private_key_representation"])

    def test_stage_independent_selection_and_identity(self):
        d = c.construction("ml-kem", "fips203-oqs016-v1")
        x = d["configurations"][0]
        self.assertEqual(c.select(d, parameters=x["parameters"]), x)
        self.assertEqual(c.configuration_id(d, x["parameters"]), x["id"])
        other = copy.deepcopy(d); other["configurations"].reverse()
        self.assertEqual(c.select(other, configuration=x["id"]), x)

    def test_communication_and_storage_are_distinct(self):
        d = c.construction("ml-kem", "fips203-oqs016-v1")
        result = c.costs(d, d["configurations"][0])
        self.assertEqual(result["communication"]["fresh_exchange_bytes"], 1568)
        self.assertEqual(result["communication"]["reuse"]["total_bytes"], 4640)
        self.assertEqual(result["sizes_bytes"]["private_key"], 1632)
        self.assertEqual(result["working_ram"]["status"], "requires-matching-memory-profile")

    def test_unknown_is_not_zero(self):
        d = c.construction("rsa-kem")
        d["configurations"][0]["sizes"]["private_key"] = None
        self.assertIsNone(c.costs(d, d["configurations"][0])["sizes_bytes"]["private_key"])
        x = copy.deepcopy(d["configurations"][0]); x["setup"]["delivery_bytes"] = None
        self.assertIsNone(c.costs(d, x)["communication"]["fresh_exchange_bytes"])

    def test_constraint_domain_can_evaluate_unlisted_tuple(self):
        # Plumbing-only domain, not a cryptographic construction.
        d = {"scheme":"fixture", "release":"1", "specification_sha256":"0"*64,
             "parameter_domain":{"kind":"constrained", "fields":{"n":{"type":"integer", "minimum":8, "maximum":1024}},
                 "constraints":[{"operator":"eq", "arguments":[{"mod":[{"param":"n"},8]},0]}]},
             "configurations":[], "size_formulas":{"public_key":{"mul":[2,{"param":"n"}]},"ciphertext":8,"private_key":16,"shared_secret":32},
             "setup":{"kind":"none", "delivery_bytes":0},
             "private_key_representation":"Complete 16-byte fixture encoding"}
        x = c.select(d, parameters={"n":24})
        self.assertEqual(x["sizes"]["public_key"], 48)
        self.assertEqual(x["private_key_representation"],d["private_key_representation"])
        self.assertEqual(c.costs(d,x)["communication"]["fresh_exchange_bytes"],56)
        with self.assertRaises(ValueError): c.select(d, parameters={"n":25})
        with self.assertRaises(ValueError): c.select(d, parameters={"n":True})

    def test_invalid_tuple_not_silently_rounded(self):
        d = c.construction("frodokem")
        p = copy.deepcopy(d["configurations"][0]["parameters"]); p["n"] = 9
        with self.assertRaises(ValueError): c.select(d, parameters=p)

    def test_large_integers_remain_exact(self):
        value = (1 << 2048)+1
        self.assertEqual(c.expression({"ceil_div":[value,8]},{}),(value+7)//8)

    def test_expression_is_not_executable(self):
        for expr in ("__import__('os')", {"eval":"1+1"}, {"mul":[1 << 4095, 1 << 4095]}):
            with self.assertRaises(ValueError): c.expression(expr,{})


if __name__ == "__main__": unittest.main()

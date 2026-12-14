"""Check deterministic parts of the QFESTA one-trial rate argument."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from math import comb, gcd, isqrt, prod
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent / "fixtures/qfesta"
sys.path.insert(0, str(HERE))
try:
    import count_rates as law
finally:
    sys.path.pop(0)


class RateLawTests(unittest.TestCase):
    def test_all_settings_exclude_unoriented_squares(self):
        law.rate_check.check_inputs()
        classes = Counter(map(law.square_exclusion, law.rate_check.parameters()))
        self.assertEqual(classes, {"outside": 34, "nonsquare": 30})
        # Here L itself is a square. This case must not get credit.
        with self.assertRaises(AssertionError):
            law.square_exclusion((0, "d", 23, 4, 0, 0))

    def test_composite_residual_and_rejected_factors(self):
        # The exponent test certifies a square root, not primality.
        m = 661 * 1321
        self.assertEqual(m % 8, 5)
        self.assertTrue(all(m % p for p in law.original.PRIMES))
        self.assertEqual(pow(2, (m-1)//2, m), m-1)
        for value, expected in [(m,1), (2*m,2), (3*m,0), (9*m,1), (3*7,0), (547,0)]:
            self.assertEqual(law.accepted_halves(value), expected)
            self.assertEqual(law.original.guaranteed(value), bool(expected))
        for value in range(1, 5001):
            if isqrt(value)**2 != value:
                self.assertEqual(bool(law.accepted_halves(value)), law.original.guaranteed(value))

    def test_signed_order_and_exact_fractions(self):
        cases = [c for c in law.rate_check.parameters() if c[4] <= 1_000_000]
        rows = json.loads((HERE/"small-rates.json").read_bytes())["cases"]
        self.assertEqual(len(rows), 13)
        self.assertEqual([(r["scale"], r["degree"], r["height"]) for r in rows],
                         [(c[0], c[1], c[4]) for c in cases])
        self.assertEqual(sum(r["signed"] for r in rows), 6_612_525)
        self.assertEqual([sum(r["counts"][i] for r in rows) for i in range(3)],
                         [772659, 44784, 11878])
        self.assertEqual(rows[0]["probability"], "54/1183")
        for case, row in zip(cases, rows):
            _, _, p, value, h, radius = case
            self.assertGreater(Fraction(row["probability"]), Fraction(3,100))
            if h > 2000:
                continue
            self.assertEqual(law.exact(case), row)
            # Enumerate signed, ordered draws directly. No orbit grouping.
            total = Fraction()
            for z in range(-radius, radius+1):
                t = isqrt(h-z*z)
                for w in range(-t, t+1):
                    v = value - p*(z*z+w*w)
                    if law.original.guaranteed(v):
                        total += Fraction(1, (2*radius+1)*(2*t+1)*(1+(v & 1)))
            self.assertEqual(total, Fraction(row["probability"]))

    def test_sufficient_one_dimensional_sum(self):
        # Count by radius squared, independently of the weighted summation.
        primorial = prod(law.original.PRIMES)
        for case in law.rate_check.parameters():
            scale, degree, p, value, h, radius = case
            if h > 2000:
                continue
            multiplicities = Counter(z*z+w*w for z in range(-radius, radius+1)
                                     for w in range(-radius, radius+1) if z*z+w*w <= h)
            total = 0
            for n in range(1, h+1, 8):
                v = value-p*n
                self.assertEqual(v%8,5)
                if gcd(v, primorial) == 1 and pow(2, (v-1)//2, v) == v-1:
                    self.assertEqual(law.accepted_halves(v), 1)
                    total += multiplicities[n]
            self.assertLessEqual(Fraction(total, 2*(2*radius+1)**2),
                                 Fraction(law.exact(case)["probability"]))
            if scale == 12 and degree == "d":
                self.assertEqual(total, 32)
                self.assertGreaterEqual(8192*total, (2*radius+1)**2)

    def test_endpoint_receipt(self):
        report = json.loads((HERE/"endpoint-replay.json").read_bytes())
        pins = json.loads((HERE/"inputs.json").read_bytes())
        self.assertEqual(report["revision"], pins["published_revision"])
        self.assertEqual(report["sampler_sha256"], pins["published_files"]["bounded_sampler.py"])
        for kind in ("challenge", "response"):
            data = (HERE/f"rate-{kind}.json").read_bytes()
            self.assertEqual(report[kind+"_sha256"], sha256(data).hexdigest())
        check = law.rate_check
        vector = check.read(HERE/"rate-challenge.json")
        answers = check.read(HERE/"rate-response.json")
        draws = list(check.sequence(vector))
        cases = list(check.parameters())
        self.assertEqual(len(report["cases"]), 2)
        for case, answer, row in zip(cases[-2:], answers[-2:], report["cases"]):
            scale, label, p, value, h, radius = case
            self.assertEqual([scale,label], [128,row["degree"]])
            self.assertEqual([scale,label], answer[:2])
            self.assertEqual(row["scale"], scale)
            self.assertEqual((row["hits"], row["calls"]), (160,320))
            counts = [0,0,0]
            for index in answer[2]:
                z,w,half = check.decode(draws[index], h, radius)
                halves = law.accepted_halves(value - p*(z*z+w*w))
                self.assertLess(half, halves)
                counts[halves] += 1
            self.assertEqual(row["by_number_of_swaps"], counts)
            self.assertEqual(row["accepted"], counts[1]+2*counts[2])

    def test_review_lower_tail(self):
        check = law.rate_check
        # Thin to rate 1/b. On X < 160, the least squared coefficient
        # gives the denominator in the second-moment bound.
        for b, k, risk in [(257, 12, 22), (161, 64, 134)]:
            self.assertLessEqual(2*k, check.K)
            self.assertGreaterEqual(Fraction(1,b-1)-Fraction(1,1<<258), Fraction(1,b))
            def coefficient(x):
                return sum(comb(x,j)*(1-b)**j*comb(check.DRAWS-x,k-j)
                           for j in range(k+1))
            minimum = min(coefficient(x)**2 for x in range(check.HITS))
            mean_square = comb(check.DRAWS,k)*(b-1)**k
            self.assertGreater(minimum, (64*mean_square) << risk)

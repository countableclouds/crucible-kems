"""Specific tests of the public-coin check. These do not draw a challenge."""
from collections import Counter
from fractions import Fraction
import importlib.util
from math import comb, isqrt
from pathlib import Path
import tempfile
import unittest

FIXTURES = Path(__file__).resolve().parent / "fixtures/qfesta"
spec = importlib.util.spec_from_file_location("rate_check", FIXTURES / "rate_check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class RateTests(unittest.TestCase):
    def test_inputs_and_error(self):
        check.check_inputs()
        self.assertEqual((check.DRAWS, check.K, check.HITS), (65536, 128, 160))
        self.assertEqual(len(list(check.parameters())), 64)
        ratio = Fraction(1)
        for j in range(check.K):
            ratio *= Fraction(check.DRAWS-j, check.HITS-j)
        for power, bound in [(14, 566), (12, 310)]:
            risk = 64*ratio / (1 << (check.K*power))
            self.assertGreater(risk, Fraction(1, 1 << (bound+1)))
            self.assertLess(risk, Fraction(1, 1 << bound))

    def test_difference_polynomial(self):
        a = [(i+2)**81 % check.PRIME for i in range(check.K)]
        saved = a.copy()
        # Direct polynomial evaluation at irregular positions tests the
        # recurrence, exponent zero, wraparound and the last sample.
        for i, u in enumerate(check.sequence(a)):
            if i in (0, 1, 2, 92, 127, 128, 129, 173, 2507, 43662, 65535):
                self.assertEqual(u, sum(v*comb(i, j) for j, v in enumerate(a)) % check.PRIME)
        self.assertEqual(i, 65535)
        self.assertEqual(a, saved)
        for bad in [a[1:], a+[1], (-1,)*check.K]:
            with self.assertRaises(ValueError):
                next(check.sequence(bad))
        for v in [True, 3.0, -1, check.PRIME]:
            with self.assertRaises(ValueError):
                next(check.sequence([v] + a[1:]))

    def test_truncation_charges_nothing_extra(self):
        for height in [0, 1, 3, 4, 5, 9, 35, 136]:
            radius = isqrt(height)
            a = 2*radius+1
            for size in [2, 97, 1024, 3571]:
                counts = Counter(check.decode(i, height, radius, size) for i in range(size))
                remaining = counts.pop(None, 0)
                used = 0
                for z in range(-radius, radius+1):
                    t = isqrt(height-z*z)
                    for w in range(-t, t+1):
                        slots = 2*a*(2*t+1)
                        for bit in [0, 1]:
                            hits = counts[z, w, bit]
                            self.assertEqual(hits, size//slots)
                            used += hits
                self.assertEqual(used+remaining, size)

    def test_no_manufactured_hits(self):
        # Exercise the verifier with a trivial toy predicate, then require
        # distinct identities, ordering, range, cardinality and predicate.
        cases = list(check.parameters())
        draws = [0] * check.DRAWS
        good = [[c[0], c[1], list(range(check.HITS))] for c in cases]
        check.verify(cases, draws, good, lambda _: True)
        with self.assertRaises(ValueError):
            check.verify(cases, draws, good, lambda _: False)
        for rows in [good[1:], good + [good[0]], good[::-1], [good[1]] + good[1:]]:
            with self.assertRaises(ValueError):
                check.verify(cases, draws, rows, lambda _: True)
        indices = good[0][2]
        for bad in [indices[:1] + indices[:-1], indices[::-1], indices[:-1],
                    [False] + indices[1:], [0.0] + indices[1:], [-1] + indices[1:],
                    indices + [check.HITS], indices[:-1] + [check.DRAWS]]:
            with self.assertRaises(ValueError):
                check.verify(cases, draws, [[10, "d", bad]] + good[1:], lambda _: True)

    def test_challenge_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "once.json"
            check.save(path, [123])
            with self.assertRaises(FileExistsError):
                check.save(path, [456])
            self.assertEqual(check.read(path), [123])
            path.write_bytes(b" " * 100001)
            with self.assertRaises(ValueError):
                check.read(path)

    def test_limits_of_pair_lists(self):
        lower = {}
        for scale, label, p, value, _, radius in check.parameters():
            self.assertGreater((p-1)**2, value)
            m = radius >> 15
            b = 2*isqrt(value//p - (radius-m)**2) + 1
            remaining = Fraction(1, 1 << 14) - Fraction(2*m, 2*radius+1)
            per_pair = Fraction(8, (2*radius+1)*b)
            lower[scale, label] = remaining / per_pair
        for label, bits in [("d",101), ("D",232)]:
            self.assertGreater(lower[128,label], 1 << bits)
            self.assertLess(lower[128,label], 1 << (bits+1))
        self.assertLess(Fraction(1, 1 << 566) + 2*Fraction(3,8)**128
                        + 8*Fraction(3,4)**1024 + Fraction(1, 1 << 231),
                        Fraction(1, 1 << 128))

    def test_example_and_independent_polynomial(self):
        direct_spec = importlib.util.spec_from_file_location("replay_rate", FIXTURES / "replay_rate.py")
        direct = importlib.util.module_from_spec(direct_spec)
        direct_spec.loader.exec_module(direct)
        pred_spec = importlib.util.spec_from_file_location("norm_predicate", check.PREDICATE)
        pred = importlib.util.module_from_spec(pred_spec)
        pred_spec.loader.exec_module(pred)
        challenge = check.read(FIXTURES / "rate-challenge.json")
        response = check.read(FIXTURES / "rate-response.json")
        cases = list(check.parameters())
        draws = list(check.sequence(challenge))
        check.verify(cases, draws, response, pred.guaranteed)
        # This weaker conclusion is fully deterministic even for a supplied
        # challenge. Distinct indices may encode the same unordered pair.
        counts = []
        for case, (_, _, indices) in zip(cases, response):
            _, _, p, value, height, radius = case
            pairs = set()
            for i in indices:
                z, w, _ = check.decode(draws[i], height, radius)
                pairs.add(tuple(sorted((abs(z), abs(w)))))
            signed = units = 0
            for a, b in pairs:
                v = value - p*(a*a+b*b)
                self.assertTrue(pred.guaranteed(v))
                copies = (1+(a>0))*(1+(b>0))
                for first in {a,b}:
                    width = 2*isqrt(height-first*first)+1
                    units += (copies << 384)//((2*radius+1)*width*(1+(v&1)))
                    signed += copies
            self.assertGreater(units, 1 << (384-247))
            counts.append((len(pairs), signed))
        self.assertEqual(counts[0], (2,12))
        self.assertEqual(tuple(map(sum, zip(*counts))), (9325,74528))
        at = direct.polynomial(challenge)
        for i in [0,1,127,138,1024,24913,64182,65535]:
            self.assertEqual(draws[i], at(i))
        # Change the actual field value at one supplied index to an
        # omitted slot, keeping all counts, labels and ordering unchanged.
        draws[response[0][2][0]] = check.PRIME-1
        with self.assertRaisesRegex(ValueError, "invalid evidence"):
            check.verify(cases, draws, response, pred.guaranteed)

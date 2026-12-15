"""Repeat observations are a publication check. They can never supply plotted values."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from crucible_schemes import qualification as q, reference as r, reference_repeat as repeat
from crucible_schemes.publication import TimingReviewRequired


class RepeatTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Path(temporary.name)
        (self.store / "repeat").mkdir()
        self.plan = [{"id": str(i) * 64, "binary": "b" * 64, "medians": [100, 100, 100],
                      "request": str(i) * 64} for i in (1, 2)]
        self.prior = self.counters(1)
        self.rounds = [{"format": repeat.FORMAT, "round": n, "preparation_sha256": "c" * 64,
                        "plan_sha256": q.c.digest(self.plan),
                        "before": self.counters(n * 100000), "after": self.counters(n * 100000 + 50000),
                        "rows": [[item["request"], n * 100000 + i * 20000, n * 100000 + (i + 1) * 20000,
                                  [100, 100, 100] * 20] for i, item in enumerate(self.plan)]}
                       for n in range(1, 6)]

    @staticmethod
    def counters(tick):
        return {"monotonic_ns": tick, "boot_sha256": "a" * 64, "cpu_ticks": tick,
                "cpu_steal_ticks": 0, "swap_in_pages": 0, "swap_out_pages": 0}

    def write(self, records):
        for n, obj in enumerate(records, 1):
            r.write(self.store / "repeat" / f"{n}.json", q.seal(obj))

    def audit(self):
        return repeat.audit(self.store, self.plan, self.prior, "c" * 64)

    def test_all_rounds_are_required_even_if_resealed(self):
        self.write(self.rounds[:4])
        with self.assertRaisesRegex(ValueError, "five repeat"):
            self.audit()
        self.write(self.rounds)
        self.assertEqual(self.audit()["measured_calls"], 600)
        self.assertFalse(self.audit()["review"])
        (self.store / "repeat" / "alternate.json").touch()
        with self.assertRaisesRegex(ValueError, "five repeat"):
            self.audit()

    def test_order_boot_duration_and_accounting_must_match(self):
        for alter in (
                lambda x: x.update(round=True),
                lambda x: x.update(plan_sha256="0" * 64),
                lambda x: x.update(preparation_sha256="f" * 64),
                lambda x: x["rows"].reverse(),
                lambda x: x["rows"].pop(),
                lambda x: x["rows"][0].__setitem__(1, 10),
                lambda x: x["rows"][1].__setitem__(1, x["rows"][0][2] - 1),
                lambda x: x["rows"][1][3].pop(),
                lambda x: x["rows"][1][3].__setitem__(9, 1_000_000),
                lambda x: x["rows"][1][3].__setitem__(0, True),
                lambda x: x["rows"][1][3].__setitem__(0, -1),
                lambda x: x["before"].update(boot_sha256="b" * 64),
                lambda x: x["after"].update(boot_sha256="b" * 64),
                lambda x: x["after"].update(cpu_steal_ticks=600),
                lambda x: x["after"].update(swap_out_pages=1)):
            rounds = deepcopy(self.rounds)
            alter(rounds[0])
            self.write(rounds)
            with self.subTest(line=alter.__code__.co_firstlineno), self.assertRaises(ValueError):
                self.audit()

    def test_drift_in_either_direction_and_one_variable_operation(self):
        for block in self.rounds:
            block["rows"][0][3] = [80, 125, 100] * 20
        self.write(self.rounds)
        self.assertFalse(self.audit()["review"])
        for block in self.rounds:
            block["rows"][0][3] = [79, 125, 100] * 20
        self.write(self.rounds)
        self.assertEqual(self.audit()["review"],
                         [{"request": "1" * 64, "medians_ns": {"keygen": [100, 79]}}])
        for block in self.rounds:
            block["rows"][0][3] = [79, 126, 100] * 20
        self.write(self.rounds)
        with self.assertRaisesRegex(TimingReviewRequired, "1.25x"):
            self.audit()

    def test_use_all_100_observations_and_do_not_omit_a_slow_round(self):
        for block in self.rounds:
            block["rows"][0][3] = [100, 100, 100] * 10 + [170, 100, 100] * 10
        self.rounds[0]["rows"][0][3][0] = 170
        self.write(self.rounds)
        with patch.object(repeat.native, "worker", side_effect=AssertionError("Executed a worker")):
            self.assertEqual(self.audit()["review"][0]["medians_ns"], {"keygen": [100, 170]})
        for block in self.rounds:
            block["rows"][0][3] = [0, 100, 100] * 20
        self.write(self.rounds)
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            self.audit()

    def test_outputs_must_have_the_advertised_length_in_every_phase(self):
        sizes = {"public_key": 8, "private_key": 17, "ciphertext": 11, "shared_secret": 32}
        events = [dict(event="setup", duration_ns=10, guard_bytes=64, driver_io_capacity_bytes=100,
                       verification_capacity_bytes=32), dict(event="clock", resolution_ns=1, minimum_positive_pair_ns=10)]
        for phase, count in (("first-call", 1), ("warmup", 3), ("measured", 20)):
            for trial in range(count):
                for op in ("keygen", "encapsulate", "decapsulate"):
                    check = op == "decapsulate"
                    events.append(dict(event="sample", phase=phase, trial=trial, operation=op, duration_ns=100,
                                       status=0, lengths_valid=True, lengths=sizes.copy(), agreement_checked=check,
                                       agreement=True if check else None))

        def samples():
            stream = b"\n".join(json.dumps(e).encode() for e in events)
            return repeat._samples({"status": "complete"}, stream, sizes)

        self.assertEqual(samples(), [100] * 60)
        for phase in ("first-call", "warmup", "measured"):
            for op, key in (("keygen", "public_key"), ("keygen", "private_key"),
                            ("encapsulate", "ciphertext"), ("encapsulate", "shared_secret"),
                            ("decapsulate", "shared_secret")):
                target = next(e for e in events if e.get("phase") == phase and e["operation"] == op)
                target["lengths"][key] = 0
                with self.subTest(phase=phase, op=op, key=key), self.assertRaisesRegex(ValueError, "output length"):
                    samples()
                target["lengths"][key] = sizes[key]

    def test_different_local_executable_is_never_run(self):
        item = self.plan[0]
        local = self.store / "attempts" / "measurements" / item["request"] / "attempt-0001" / "runs" / item["id"]
        (local / "package").mkdir(parents=True)
        (local / "build").mkdir()
        (local / "build" / "kem-runner").write_text("different")
        with patch.object(repeat.native, "worker", side_effect=AssertionError("Executed a worker")):
            with self.assertRaisesRegex(ValueError, "changed"):
                repeat._worker(self.store.resolve(), item)

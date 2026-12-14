"""Timing holds preserve the measurements and the shape of a real ladder."""
from copy import deepcopy
import unittest

from crucible_schemes import projection, publication, timing_quality


def run(position, base=1_000_000):
    computation = {
        op: {"complete": True, "planned": 100, "recorded": 100,
             "duration_ns": {"median": base, "n": 100}, "worker_medians_ns": [base] * 5}
        for op in timing_quality.OPERATIONS
    }
    return {"scheme": "fixture", "release": "v1", "configuration": str(position), "native_evidence": [{
        "status": "measured", "profile": {"sampling": {"workers": 5, "trials": 20}},
        "computation": computation,
    }]}


class TimingReviewTests(unittest.TestCase):
    def test_simultaneous_slowdowns_hold_the_entire_route(self):
        rows = [run(i) for i in range(1, 65)]
        record = rows[42]["native_evidence"][0]
        # Rounded worker medians in ms from the original CSIDH Level 43 run.
        for op, values in zip(timing_quality.OPERATIONS, [
                [137.7, 143.7, 82.3, 50.8, 35.3],
                [347.1, 366.7, 223.7, 125.0, 92.0],
                [232.4, 251.2, 114.0, 81.6, 55.7]]):
            item = record["computation"][op]
            item["worker_medians_ns"] = [x * 1_000_000 for x in values]
            item["duration_ns"]["median"] = values[2] * 1_000_000
        snapshot = deepcopy(rows)
        result = projection.timing_review(rows)
        self.assertEqual(result["checked"], 64)
        self.assertEqual([x["position"] for x in result["flagged"]], [43])
        self.assertIn("Worker 1", result["flagged"][0]["issues"][0])
        # A stale or altered summary must never be enough to pass publication.
        resource = {"configurations": rows, "timing_review": {"checked": 64, "flagged": []}}
        with self.assertRaisesRegex(publication.TimingReviewRequired, "positions 43"):
            publication.check_timings(resource, [row["configuration"] for row in rows])
        self.assertEqual(rows, snapshot)

    def test_a_reproducible_step_is_valid_even_when_both_neighbors_are_faster(self):
        rows = [run(1), run(2, 5_000_000), run(3)]
        self.assertEqual(projection.timing_review(rows)["flagged"], [])
        publication.check_timings({"configurations": rows}, ["1", "2", "3"])

    def test_paired_workers_and_a_sustained_single_operation_shift(self):
        computation = run(1, 100)["native_evidence"][0]["computation"]
        first = computation["keygen"]["worker_medians_ns"]
        second = computation["encapsulate"]["worker_medians_ns"]
        first[0] = 200
        second[1] = 200
        self.assertEqual(timing_quality.timing_issues(computation), [])
        second[1] = 100
        second[0] = 199
        self.assertEqual(timing_quality.timing_issues(computation), [])
        second[0] = 200
        self.assertEqual(len(timing_quality.timing_issues(computation)), 1)
        second[0] = 100
        first[1] = 200
        self.assertIn("keygen", timing_quality.timing_issues(computation)[0])

    def test_a_pooled_median_cannot_fall_outside_the_worker_range(self):
        for pooled in (999, 2001):
            row = run(1, 1000)
            item = row["native_evidence"][0]["computation"]["keygen"]
            item["worker_medians_ns"] = [1000, 1100, 1200, 1900, 2000]
            item["duration_ns"]["median"] = pooled
            with self.assertRaisesRegex(ValueError, "Pooled median"):
                publication.check_timings({"configurations": [row]}, ["1"])

    def test_zero_is_preserved_for_diagnostics_but_unfit_for_publication(self):
        row = run(1, 0)
        review = projection.timing_review([row])
        self.assertIn("timer did not resolve", review["flagged"][0]["issues"][0])
        with self.assertRaises(publication.TimingReviewRequired):
            publication.check_timings({"configurations": [row]}, ["1"])

    def test_nonstandard_missing_or_reordered_evidence_cannot_pass_audit(self):
        for workers in [None, [], [1] * 4, [1] * 6, [True] * 5, ["1"] * 5, [0] * 5,
                        [float("inf")] * 5, [float("nan")] * 5, [-1] * 5]:
            with self.subTest(workers=workers):
                row = run(1)
                row["native_evidence"][0]["computation"]["keygen"]["worker_medians_ns"] = workers
                with self.assertRaises(ValueError):
                    publication.check_timings({"configurations": [row]}, ["1"])
        row = run(1)
        row["native_evidence"][0]["profile"]["sampling"]["trials"] = 2
        self.assertEqual(projection.timing_review([row])["unassessed"], 1)
        with self.assertRaises(ValueError):
            publication.check_timings({"configurations": [row]}, ["1"])
        for rows in ([], [run(2), run(1)], [run(1), run(1)]):
            with self.assertRaises(ValueError):
                publication.check_timings({"configurations": rows}, ["1", "2"])

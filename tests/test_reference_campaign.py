"""Campaign gating with a real native fixture and explicit synthetic controls."""
from copy import deepcopy
import time
import unittest
from unittest.mock import patch
import zipfile

from crucible_schemes import catalogue as c, publication, qualification as q, reference as ref
from crucible_schemes import reference_campaign as run, reference_capabilities as caps
from crucible_schemes import reference_cohort as cohort, workflow
import test_qualification as qualification
import test_workflow as native_fixture
import test_reference_capabilities as fixtures


def sample_window(key, index=1, elapsed=100_000_000):
    before = {"boot_sha256": "a" * 64, "monotonic_ns": index * 2000, "cpu_ticks": index * 5000,
              "cpu_steal_ticks": 0, "swap_in_pages": 0, "swap_out_pages": 0}
    after = {**before, "monotonic_ns": index * 2000 + 1000, "cpu_ticks": index * 5000 + 1000}
    return {"key": key, "status": "complete", "started_utc": f"2024-01-01T0{index}:00:00Z",
            "finished_utc": f"2024-01-01T0{index}:15:00Z", "before": before, "after": after,
            "samples": [{"phase": phase, "index": i, **qualification.sample(name, elapsed)}
                        for phase in q.POLICY["phases"] for i in range(7)
                        for name in (q.CONTROLS if i % 2 == 0 else q.CONTROLS[::-1])]}


class CohortTests(unittest.TestCase):
    def setUp(self):
        self.assessment = {"sessions": [{"finished_utc": "2023-12-31T00:00:00Z"}],
                           "comparisons": {key: {"phase_medians_ns": [100_000_000] * 6} for key in q.CONTROLS}}

    def check(self, first, second):
        return cohort.stability([q.seal(first), q.seal(second)], ["a", "b"], self.assessment, {})

    def test_reviewed_current_releases_are_exact_and_complete(self):
        plan, routes = cohort.plan()
        self.assertEqual((len(routes), sum(len(b["profiles"]) for b in routes.values())), (11, 490))
        self.assertEqual({k: len(b["profiles"]) for k, b in routes.items()}, {
            "classic-mceliece@rate-research-v2": 63, "csidh-kem@csidh-action-v1": 64,
            "dhkem-x25519@curve-compressed-v2": 50, "frodokem@anchor-research-v3": 80,
            "hqc@staged-v51-research-v4": 67, "ml-kem@compressed-research-v4": 6,
            "mr39@mr39-ladder-v1": 10, "qfesta-kem@qfesta-split-v1": 32, "rsa-kem@5": 50,
            "sntrup@4": 18, "teaching-dh-kem@7": 50})
        self.assertEqual(plan["measurement"]["sampling"], {"workers": 5, "warmups": 3, "trials": 20, "memory_trials": 5})
        self.assertEqual(plan["measurement"]["profile_sha256"], plan["policy"]["profile_sha256"])
        self.assertEqual(plan, cohort.plan()[0])
        changed = deepcopy(routes)
        changed["csidh-kem@csidh-action-v1"]["profiles"].reverse()
        with self.assertRaisesRegex(ValueError, "mapping"):
            cohort.checked_routes(plan["policy"], changed)
        with self.assertRaisesRegex(ValueError, "Missing"):
            cohort.checked_routes(plan["policy"], {})

    def test_local_native_recipe_inputs_participate_in_the_measurement_digest(self):
        paths = {r["path"] for r in ref.producer_inputs()}
        self.assertTrue({"upstream/mceliece-rate/gf.c", "upstream/mceliece-rate/benes.c",
                         "upstream/mceliece-rate/research_kem.c", "upstream/mceliece-rate/research_kem.h",
                         "implementations/sntrup_research_core.c", "implementations/sntrup_research_core.h"
                         }.issubset(paths))

    def test_stable_controls_cover_the_same_boot_and_complete_order(self):
        self.assertEqual(self.check(sample_window("a"), sample_window("b", 2))["status"], "stable")
        for kind in ("wrong-route", "wrong-boot", "overlap", "missing-sample", "corruption"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                second = sample_window("b", 2)
                if kind == "wrong-route":
                    second["key"] = "a"
                elif kind == "wrong-boot":
                    second["before"]["boot_sha256"] = second["after"]["boot_sha256"] = "b" * 64
                elif kind == "overlap":
                    second["before"]["monotonic_ns"] = 2999
                elif kind == "missing-sample":
                    second["samples"].pop()
                else:
                    second["samples"][0]["checksum"] = "f" * 16
                self.check(sample_window("a"), second)

    def test_tight_individual_windows_cannot_conceal_across_scheme_drift(self):
        result = self.check(sample_window("a", 1, 94_000_000), sample_window("b", 2, 106_000_000))
        for name in ("integer-mix", "memory-4mib", "memory-8mib", "memory-64mib"):
            self.assertIn(name + ":between-route-spread", result["issues"])
        self.assertEqual(result["diagnostics"], ["memory-sweep:between-route-spread"])
        self.assertEqual(result["status"], "unstable")

    def test_paging_steal_and_local_drift_are_independent_gates(self):
        second = sample_window("b", 2)
        second["after"].update(cpu_steal_ticks=11, swap_in_pages=1)
        for row in second["samples"]:
            if row["phase"] == "late" and row["control"] == "memory-64mib":
                row["elapsed_ns"] *= 2
                row["process_cpu_ns"] *= 2
        issues = self.check(sample_window("a"), second)["issues"]
        for reason in ["cpu-steal", "paging", "memory-64mib:phase-drift"]:
            self.assertIn("session-2:" + reason, issues)

    def test_only_16_mib_drift_is_diagnostic_across_windows(self):
        for name in ("integer-mix", "memory-4mib", "memory-8mib", "memory-sweep", "memory-64mib"):
            second = sample_window("b", 2)
            for row in second["samples"]:
                if row["control"] == name and row["phase"] == "late":
                    row.update(elapsed_ns=112_000_000, process_cpu_ns=112_000_000)
            result = self.check(sample_window("a"), second)
            diagnostic = name == "memory-sweep"
            self.assertEqual(result["status"], "stable" if diagnostic else "unstable")
            self.assertEqual(result["relative_spread"][name], 0.12)
            observed = {name + ":between-route-spread", "session-2:" + name + ":phase-drift"}
            self.assertEqual(set(result["issues"]), set() if diagnostic else observed)
            self.assertEqual(set(result["diagnostics"]), observed if diagnostic else set())

    def test_across_scheme_limits_include_equality(self):
        for name in q.SPREAD_CONTROLS:
            for over in (0, 1):
                with self.subTest(name=name, over=over):
                    second = sample_window("b", 2)
                    ns = (110_000_000 if name == "memory-64mib" else 105_000_000) + over
                    for row in second["samples"]:
                        if row["control"] == name:
                            row.update(elapsed_ns=ns, process_cpu_ns=ns)
                    result = self.check(sample_window("a"), second)
                    self.assertEqual(result["issues"], [name + ":between-route-spread"] if over else [])
                    self.assertEqual(result["status"], "unstable" if over else "stable")

    def test_receipt_must_be_fresh_and_within_window(self):
        window = sample_window("a")
        window.update(operation_start="2024-01-01T01:02:00Z", operation_finish="2024-01-01T01:13:00Z")
        row = {"reused": False, "selected_attempt": 1, "started_utc": "2024-01-01T01:03:00Z",
               "finished_utc": "2024-01-01T01:12:00Z"}
        cohort.check_attempts({"collection": [row], "configurations": 1}, window)
        for delta in ({"reused": True}, {"selected_attempt": 2}, {"started_utc": window["started_utc"]},
                      {"finished_utc": window["finished_utc"]}):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                cohort.check_attempts({"collection": [{**row, **delta}], "configurations": 1}, window)


class CampaignIntegration(unittest.TestCase):
    """The fixture executes native code on collection only. No timing claims."""
    tearDown = fixtures.ReferenceCapabilityTests.tearDown
    record = qualification.QualificationTests.record
    write_record = qualification.QualificationTests.write_record

    def setUp(self):
        # The fixture tests receipt replay on unpinned development machines.
        # Its two-byte copy can take zero ticks. A busy loop varies severalfold
        # across local CPU cores. Use a short POSIX delay in this fixture only.
        delay = """#define _POSIX_C_SOURCE 200809L
#include <time.h>
static void test_work(void) {
    const struct timespec pause = {0, 250000};
    (void)nanosleep(&pause, NULL);
}
"""
        code = delay + native_fixture.FIXTURE
        for function in ("ce_keygen", "ce_encapsulate", "ce_decapsulate"):
            start = code.index("{", code.index("int " + function)) + 1
            code = code[:start] + " test_work();" + code[start:]
        with patch.object(native_fixture, "FIXTURE", code):
            fixtures.ReferenceCapabilityTests.setUp(self)
        self.campaign = self.root / "qualification"
        q.create(self.campaign, self.profile, self.store)
        self.plan = q.load(self.campaign)
        for number in range(1, 4):
            row = self.record(number)
            for key in ("started_utc", "finished_utc"):
                row[key] = row[key].replace("2026", "2020")
            self.write_record(row)
        self.key = "workflow-fixture@draft-1"
        self.binding = publication.resolve({"scheme": "workflow-fixture", "release": "draft-1",
            "website_scheme": "workflow-fixture", "website_version": "draft-1", "implementation": "fixture-v1",
            "profiles": [{"configuration": self.definition["configurations"][0]["id"],
                          "profile_id": "test-only", "protocol_sha256": "0" * 64}]})
        self.protocol = q.seal({"measurement": caps.contract(self.plan["profile"]["sha256"], c.digest(ref.producer_inputs()))})
        self.patches.enter_context(patch.object(cohort, "plan", return_value=(self.protocol, {self.key: self.binding})))
        points = sample_window("a")
        # The five recheck rounds use real monotonic worker intervals.
        ticks = iter(range(1, 13))
        def counters(cpu):
            return {**points["before"], "cpu_ticks": next(ticks) * 1000, "monotonic_ns": time.monotonic_ns()}
        self.patches.enter_context(patch.object(q, "counters", side_effect=counters))
        self.patches.enter_context(patch.object(q, "run_control", side_effect=lambda exe, name: qualification.sample(name)))

        def compile_test_control(campaign, tmp):
            # Same non-executable marker as the three synthetic sessions.
            path = tmp / "control"
            path.write_bytes((campaign / "sessions/01/control").read_bytes())
            return path, {"executable_sha256": ref.sha(path)}
        self.patches.enter_context(patch.object(q, "compile_control", side_effect=compile_test_control))

    def test_real_batch_clean_replay_and_no_duplicate_measurement(self):
        self.assertEqual(run.prepare(self.store, self.profile, "c" * 40)["status"], "prepared")
        self.assertEqual(run.prepare(self.store, self.profile, "c" * 40)["builds"], 0)
        ready = run.collect(self.store, self.profile, self.campaign)
        self.assertEqual(ready["status"], "ready-for-review")
        self.assertFalse(ready["publication_authorized"])
        self.assertEqual(ready["repeat"]["measured_calls"], 300)
        self.assertEqual(len(ready["repeat"]["rounds"]), 5)
        source = self.store / "evidence"
        with patch.object(workflow.benchmark, "run", side_effect=AssertionError("Repeated native measurement")):
            self.assertEqual(run.collect(self.store, self.profile, self.campaign)["measurements_executed"], 0)
            with patch.object(ref, "capture", side_effect=AssertionError("Reader invoked a machine probe")):
                first = run.audit(source, "c" * 40, self.root / "reader1")
                second = run.audit(source, "c" * 40, self.root / "reader2")
        self.assertEqual(first, second)
        self.assertEqual(first["repeat"], ready["repeat"])
        self.assertEqual(first["source_commit"], "c" * 40)
        with self.assertRaisesRegex(ValueError, "Reader commit"):
            run.audit(source, "f" * 40)
        with patch.object(publication, "check_timings", side_effect=publication.TimingReviewRequired("timing anomaly")):
            with self.assertRaisesRegex(publication.TimingReviewRequired, "timing anomaly"):
                run.audit(source, "c" * 40)

        with zipfile.ZipFile(self.root / "reader1" / (self.key + ".zip")) as archive:
            self.assertIn("report/inventory.json", archive.namelist())
            self.assertIn("report/resources.json", archive.namelist())
        path = source / self.key / "window.json"
        changed = q.read(path)
        changed["samples"][0]["elapsed_ns"] = 1
        ref.write(path, q.seal({k: v for k, v in changed.items() if k != "sha256"}))
        with self.assertRaisesRegex(ValueError, "control-too-short"):
            run.audit(source, "c" * 40)

    def test_failed_native_self_test_blocks_collection_and_replay(self):
        run.prepare(self.store, self.profile, "c" * 40)
        read = caps.json_from

        def failed(path):
            native = read(path)
            native["adapter_checks"][0]["result"]["status"] = 4
            return native

        with patch.object(caps, "json_from", side_effect=failed):
            with self.assertRaisesRegex(ValueError, "self-test"):
                run.collect(self.store, self.profile, self.campaign)
            with self.assertRaisesRegex(ValueError, "self-test"):
                run.audit(self.store / "evidence", "c" * 40, self.root / "reader")
        self.assertFalse((self.root / "reader/candidate.json").exists())

    def test_control_program_must_match_before_measurement(self):
        run.prepare(self.store, self.profile, "c" * 40)

        def changed(campaign, tmp):
            path = tmp / "control"
            path.write_bytes(b"unreviewed marker")
            return path, {"executable_sha256": ref.sha(path)}
        with patch.object(q, "compile_control", side_effect=changed), patch.object(ref, "evaluate") as evaluate:
            with self.assertRaisesRegex(ValueError, "differs from qualification"):
                run.collect(self.store, self.profile, self.campaign)
            evaluate.assert_not_called()

    def test_backdating_outer_batch_cannot_relabel_inner_receipts(self):
        run.prepare(self.store, self.profile, "c" * 40)
        with patch.object(ref, "now", return_value="2099-01-01T00:00:00+00:00"):
            with self.assertRaisesRegex(ValueError, "outside its original"):
                run.collect(self.store, self.profile, self.campaign)
        with self.assertRaisesRegex(ValueError, "outside its original"):
            run.audit(self.store / "evidence", "c" * 40)

    def test_machine_drift_blocks_build_even_when_cpu_label_is_identical(self):
        profile = c.read(self.profile)
        profile["machine"]["tools"]["cc"] = "different"
        ref.write(self.profile, q.seal({k: v for k, v in profile.items() if k != "sha256"}))
        with self.assertRaisesRegex(ValueError, "Machine profile"):
            run.prepare(self.store, self.profile, "c" * 40)
        self.assertFalse((self.store / "build").exists())

    def test_failed_qualification_blocks_before_any_native_work(self):
        path = self.campaign / "sessions/03/session.json"
        record = q.read(path)
        record["after"]["swap_in_pages"] = 1
        self.write_record({k: v for k, v in record.items() if k != "sha256"})
        with patch.object(workflow.benchmark, "run", side_effect=AssertionError("Measured despite failed controls")):
            with self.assertRaisesRegex(ValueError, "paging"):
                run.collect(self.store, self.profile, self.campaign)
        self.assertFalse((self.store / "evidence").exists())


if __name__ == "__main__":
    unittest.main()

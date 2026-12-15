"""Synthetic receipt tests plus a real fixed-work C oracle; no KEM estimates."""
from contextlib import ExitStack, nullcontext, redirect_stdout
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from crucible_schemes import qualification as q, reference as r
from crucible_schemes.native_v3 import native


def sample(control, elapsed=100_000_000):
    return {"control": control, "elapsed_ns": elapsed, "process_cpu_ns": elapsed,
            "checksum": q.EXPECTED_CHECKSUMS[control], "iterations": 1 << (25 if control == "integer-mix" else 27),
            "working_bytes": {"integer-mix": 0, "memory-4mib": 1 << 22, "memory-8mib": 1 << 23,
                              "memory-sweep": 1 << 24, "memory-64mib": 1 << 26}[control]}


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.context = ExitStack()
        self.addCleanup(self.context.close)
        self.root = Path(self.context.enter_context(tempfile.TemporaryDirectory()))
        self.context.enter_context(patch.object(r, "durable", side_effect=lambda p: Path(p).resolve()))
        self.context.enter_context(patch.object(r, "pinned", side_effect=lambda cpu: nullcontext()))
        self.identity = {"execution_environment": r.execution_environment(), "tools": {"cc": "synthetic"}}
        self.observations = {"usable_ram_bytes": 8 * 1024**3, "load_average": [0, 0, 0]}
        self.context.enter_context(patch.object(r, "capture", side_effect=lambda: (
            copy.deepcopy(self.identity), copy.deepcopy(self.observations))))
        self.profile = self.root / "profile.json"
        r.initialize(self.profile, "synthetic-qualification-v1", {"fixture": "not a measured machine"})
        self.store, self.campaign = self.root / "store", self.root / "campaign"
        q.create(self.campaign, self.profile, self.store)
        self.plan = q.load(self.campaign)

    def record(self, number):
        path = self.campaign / "sessions" / f"{number:02d}"
        path.mkdir()
        (path / "control").write_bytes(b"synthetic artifact, never executed")
        samples = [{"phase": phase, "index": index, **sample(control)}
                   for phase in q.POLICY["phases"] for index in range(7)
                   for control in (q.CONTROLS if index % 2 == 0 else q.CONTROLS[::-1])]
        before = {"boot_sha256": ("a" if number == 1 else "b") * 64,
                  "monotonic_ns": 1, "cpu_ticks": 100, "cpu_steal_ticks": 0,
                  "swap_in_pages": 0, "swap_out_pages": 0}
        return {"format": q.FORMAT + "-session", "campaign_sha256": self.plan["sha256"],
                "number": number, "started_utc": f"2026-12-01T0{number}:00:00Z",
                "finished_utc": f"2026-12-01T0{number}:01:00Z", "status": "complete",
                "build": {"executable_sha256": r.sha(path / "control")}, "samples": samples,
                "before": before, "after": {**before, "monotonic_ns": 10_000_000_000, "cpu_ticks": 1000}}

    def write_record(self, record):
        r.write(self.campaign / "sessions" / f"{record['number']:02d}" / "session.json", q.seal(record))

    def complete(self, transform=lambda record: None):
        for number in range(1, 4):
            record = self.record(number)
            transform(record)
            self.write_record(record)

    def test_controls_only_success_and_offline_audit_never_execute(self):
        self.complete()
        with patch.object(r, "capture", side_effect=AssertionError("Live probe")), \
                patch.object(q, "run_control", side_effect=AssertionError("Executed a control")):
            result = q.audit(self.campaign)
        self.assertEqual(result["status"], "controls-repeatable")
        self.assertFalse(result["official_reference_ready"])
        self.assertEqual(len(result["sessions"]), 3)
        self.assertTrue(result["remaining_gates"])

    def test_missing_or_crashed_slot_cannot_qualify(self):
        (self.campaign / "sessions/01").mkdir()
        result = q.audit(self.campaign)
        self.assertEqual(result["status"], "not-qualified")
        self.assertEqual(result["issues"], ["session-1:missing-receipt", "session-2:missing", "session-3:missing"])

    def test_known_failed_session_is_retained_in_assessment(self):
        self.complete(lambda record: record.update(status="failed") if record["number"] == 2 else None)
        self.assertIn("session-2:failed", q.audit(self.campaign)["issues"])

    def test_between_session_drift_fails(self):
        def change(record):
            if record["number"] == 3:
                for row in record["samples"]: row["elapsed_ns"] = 120_000_000
        self.complete(change)
        self.assertIn("integer-mix:between-session-spread", q.audit(self.campaign)["issues"])

    def test_within_session_drift_cannot_hide_behind_equal_session_medians(self):
        def change(record):
            for row in record["samples"]:
                if row["phase"] == "late": row["elapsed_ns"] = 120_000_000
        self.complete(change)
        report = q.audit(self.campaign)
        self.assertIn("session-1:integer-mix:phase-drift", report["issues"])
        self.assertEqual(report["comparisons"]["integer-mix"]["relative_spread"], 0)

    def test_control_binary_must_match_across_all_qualified_boots(self):
        def replace(record):
            if record["number"] == 2:
                program = self.campaign / "sessions/02/control"
                program.write_bytes(b"different output, same timings")
                record["build"]["executable_sha256"] = r.sha(program)
        self.complete(replace)
        self.assertIn("control-program-changed", q.audit(self.campaign)["issues"])

    def test_phase_spread_is_checked_even_if_session_medians_are_stable(self):
        def drift(record):
            for row in record["samples"]:
                ms = (96 if row["phase"] == "early" else 100) if record["number"] == 1 else (
                    100 if row["phase"] == "early" else 104)
                row.update(process_cpu_ns=ms * 1_000_000, elapsed_ns=ms * 1_000_000)
        self.complete(drift)
        report = q.audit(self.campaign)
        for name in ("integer-mix", "memory-4mib", "memory-8mib"):
            self.assertIn(name + ":between-phase-spread", report["issues"])
        self.assertNotIn("memory-64mib:between-phase-spread", report["issues"])
        self.assertEqual(report["diagnostics"], ["memory-sweep:between-phase-spread"])
        self.assertLess(report["comparisons"]["memory-sweep"]["relative_spread"], 0.05)

    def test_diagnostic_range_is_visible_and_never_substitutes_for_stable_controls(self):
        def vary(record):
            for row in record["samples"]:
                if row["control"] == "memory-sweep" and record["number"] == 1 and row["phase"] == "late":
                    row.update(elapsed_ns=120_000_000, process_cpu_ns=120_000_000)
        self.complete(vary)
        result = q.audit(self.campaign)
        self.assertEqual(result["status"], "controls-repeatable")
        self.assertFalse(result["issues"])
        self.assertEqual(result["diagnostics"], ["memory-sweep:between-phase-spread",
            "memory-sweep:between-session-spread", "session-1:memory-sweep:phase-drift"])
        self.assertEqual(result["comparisons"]["memory-sweep"]["phase_relative_spread"], 0.2)

    def test_diagnostic_control_still_requires_correct_complete_work_and_cpu_time(self):
        original = self.record(1)
        for field, value, error in (("working_bytes", 1 << 22, "operation count"),
                                    ("checksum", "0" * 16, "output changed"),
                                    (None, None, "Incomplete fixed-work")):
            record = copy.deepcopy(original)
            row = next(s for s in record["samples"] if s["control"] == "memory-sweep")
            if field:
                row[field] = value
            else:
                record["samples"].remove(row)
            with self.assertRaisesRegex(ValueError, error):
                q.assess_window(record, 1, {})
        for row in original["samples"]:
            if row["control"] == "memory-sweep":
                row["process_cpu_ns"] //= 2
        issues = q.assess_window(original, 1, {})[3]
        self.assertIn("session-1:memory-sweep:early:process-wall-mismatch", issues)

    def test_process_share_threshold_includes_exact_boundary(self):
        self.complete(lambda record: [s.update(process_cpu_ns=95_000_000) for s in record["samples"]])
        self.assertEqual(q.audit(self.campaign)["issues"], [])

    def test_large_sweep_only_allows_ten_percent_for_elapsed_spread(self):
        self.assertEqual(q.POLICY["spread_limits"], {"memory-64mib": 0.10})
        base = self.record(1)
        for high in (105_000_000, 105_000_001):
            for row in base["samples"]:
                if row["control"] == "memory-64mib":
                    ns = 95_000_000 if row["phase"] == "early" else high
                    row.update(process_cpu_ns=ns, elapsed_ns=ns)
            issues = q.assess_window(base, 1, {})[3]
            self.assertEqual(issues, [] if high == 105_000_000 else ["session-1:memory-64mib:phase-drift"])
        for row in base["samples"]:
            if row["control"] == "memory-64mib":
                row.update(process_cpu_ns=94_999_999, elapsed_ns=100_000_000)
        issues = q.assess_window(base, 1, {})[3]
        self.assertIn("session-1:memory-64mib:early:process-wall-mismatch", issues)

    def test_session_and_phase_boundaries_are_specific_to_each_control(self):
        def vary(record):
            if record["number"] == 3:
                for row in record["samples"]:
                    ns = 110_000_000 if row["control"] == "memory-64mib" else 105_000_000
                    row.update(elapsed_ns=ns, process_cpu_ns=ns)
        self.complete(vary)
        self.assertEqual(q.audit(self.campaign)["issues"], [])
        path = self.campaign / "sessions/03/session.json"
        record = q.verified(q.read(path))
        del record["sha256"]
        for row in record["samples"]:
            row["elapsed_ns"] += 1
            row["process_cpu_ns"] += 1
        self.write_record(record)
        report = q.audit(self.campaign)
        for kind in ("phase", "session"):
            for control in q.SPREAD_CONTROLS:
                self.assertIn(f"{control}:between-{kind}-spread", report["issues"])
            self.assertIn(f"memory-sweep:between-{kind}-spread", report["diagnostics"])

    def test_descheduling_does_not_pass_with_stable_medians(self):
        self.complete(lambda record: [s.update(process_cpu_ns=50_000_000) for s in record["samples"]])
        self.assertIn("session-1:integer-mix:early:process-wall-mismatch", q.audit(self.campaign)["issues"])

    def test_steal_and_paging_fail_even_with_perfect_timings(self):
        self.complete(lambda record: record["after"].update(cpu_steal_ticks=20, swap_out_pages=1))
        self.assertIn("session-1:cpu-steal", q.audit(self.campaign)["issues"])
        self.assertIn("session-1:paging", q.audit(self.campaign)["issues"])

    def test_reboot_and_separation_are_required(self):
        def change(record):
            for key in ("before", "after"): record[key]["boot_sha256"] = "a" * 64
            record["started_utc"] = f"2026-12-01T01:0{record['number']}:00Z"
            record["finished_utc"] = f"2026-12-01T01:0{record['number']}:01Z"
        self.complete(change)
        self.assertIn("reboot-not-observed", q.audit(self.campaign)["issues"])
        self.assertIn("sessions-too-close", q.audit(self.campaign)["issues"])

    def test_short_controls_are_not_qualified(self):
        self.complete(lambda record: [row.update(elapsed_ns=1) for row in record["samples"]])
        self.assertIn("session-1:integer-mix:control-too-short", q.audit(self.campaign)["issues"])

    def test_all_planned_samples_are_required(self):
        self.complete(lambda record: record["samples"].pop())
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            q.audit(self.campaign)

    def test_duplicate_samples_and_extra_sessions_are_rejected(self):
        self.complete(lambda record: record["samples"].append(record["samples"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            q.audit(self.campaign)
        (self.campaign / "sessions/04").mkdir()
        with self.assertRaisesRegex(ValueError, "successful subset"):
            q.audit(self.campaign)

    def test_deterministic_output_and_fixed_work_cannot_change(self):
        self.complete(lambda record: record["samples"][0].update(checksum="a" * 16))
        with self.assertRaisesRegex(ValueError, "output changed"):
            q.audit(self.campaign)
        bad = sample("integer-mix"); bad["iterations"] = 10
        with self.assertRaisesRegex(ValueError, "operation count"):
            q.validate_sample(bad, "integer-mix")

    def test_consistently_wrong_output_and_changed_order_are_rejected(self):
        record = self.record(1)
        bad = copy.deepcopy(record)
        for sample in bad["samples"]:
            sample["checksum"] = "b" * 16
        with self.assertRaisesRegex(ValueError, "output changed"):
            q.assess_window(bad, 1, {})
        record["samples"][:2] = record["samples"][1::-1]
        with self.assertRaisesRegex(ValueError, "sample order"):
            q.assess_window(record, 1, {})

    def test_counter_reset_is_invalid(self):
        self.complete(lambda record: record["after"].update(cpu_ticks=1))
        with self.assertRaisesRegex(ValueError, "counter reset"):
            q.audit(self.campaign)

    def test_modified_executable_or_receipt_is_rejected(self):
        self.complete()
        executable = self.campaign / "sessions/01/control"
        executable.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "executable identity"):
            q.audit(self.campaign)
        receipt = self.campaign / "sessions/01/session.json"
        value = q.read(receipt); value["number"] = 2; r.write(receipt, value)
        with self.assertRaisesRegex(ValueError, "receipt identity"):
            q.audit(self.campaign)

    def test_changed_policy_or_source_requires_new_campaign(self):
        (self.campaign / "controls.c").write_text("changed")
        with self.assertRaisesRegex(ValueError, "source changed"):
            q.load(self.campaign)

    def test_v1_can_only_document_a_predecessor(self):
        source = q.CONTROL_SOURCE.with_name("reference-controls-v1.c")
        plan = {k: v for k, v in self.plan.items() if k != "sha256"}
        plan.update(format="crucible-reference-qualification-v1", policy=q.V1_LIMITS,
                    control_source_sha256=r.sha(source))
        (self.campaign / "controls.c").write_bytes(source.read_bytes())
        r.write(self.campaign / "campaign.json", q.seal(plan))
        with self.assertRaisesRegex(ValueError, "Unsupported qualification"):
            q.audit(self.campaign)
        replacement = self.root / "v4"
        q.create(replacement, self.profile, self.store, previous=self.campaign, reason="Revise controls")
        updated = q.load(replacement)
        self.assertEqual(updated["previous"]["campaign_sha256"], q.seal(plan)["sha256"])
        self.assertEqual(updated["format"], "crucible-reference-qualification-v4")
        self.assertEqual(q.audit(replacement)["status"], "not-qualified")
        plan["policy"] = q.POLICY
        r.write(self.campaign / "campaign.json", q.seal(plan))
        with self.assertRaisesRegex(ValueError, "Unsupported qualification"):
            q.load(self.campaign, predecessor=True)

    def test_v2_can_only_document_a_predecessor(self):
        old = q.CONTROL_SOURCE.with_name("reference-controls-v2.c")
        plan = {k: v for k, v in self.plan.items() if k != "sha256"}
        plan.update(format="crucible-reference-qualification-v2", policy=q.V2_POLICY,
                    control_source_sha256=r.sha(old))
        (self.campaign / "controls.c").write_bytes(old.read_bytes())
        r.write(self.campaign / "campaign.json", q.seal(plan))
        with self.assertRaisesRegex(ValueError, "Unsupported qualification"):
            q.audit(self.campaign)
        replacement = self.root / "replacement-v4"
        q.create(replacement, self.profile, self.store, previous=self.campaign, reason="Additional workload")
        self.assertEqual(q.load(replacement)["previous"]["campaign_sha256"], q.seal(plan)["sha256"])
        self.assertEqual(q.audit(replacement)["status"], "not-qualified")

    def test_v3_cannot_be_reinterpreted_even_with_the_same_control_program(self):
        plan = {k: v for k, v in self.plan.items() if k != "sha256"}
        plan.update(format="crucible-reference-qualification-v3", policy=q.V3_POLICY)
        r.write(self.campaign / "campaign.json", q.seal(plan))
        with self.assertRaisesRegex(ValueError, "Unsupported qualification"):
            q.audit(self.campaign)
        replacement = self.root / "replacement-v4"
        q.create(replacement, self.profile, self.store, previous=self.campaign, reason="New timing policy")
        self.assertEqual(q.load(replacement)["previous"]["campaign_sha256"], q.seal(plan)["sha256"])
        self.assertEqual(q.audit(replacement)["status"], "not-qualified")
        plan["policy"] = q.POLICY
        r.write(self.campaign / "campaign.json", q.seal(plan))
        with self.assertRaisesRegex(ValueError, "Unsupported qualification"):
            q.load(self.campaign, predecessor=True)

    def test_explicit_replacement_links_previous_campaign_and_reason(self):
        replacement = self.root / "replacement"
        with self.assertRaisesRegex(ValueError, "both"):
            q.create(replacement, self.profile, self.store, previous=self.campaign)
        q.create(replacement, self.profile, self.store, previous=self.campaign, reason="Operator reviewed instability")
        self.assertEqual(q.load(replacement)["previous"]["campaign_sha256"], self.plan["sha256"])
        self.assertTrue((self.campaign / "campaign.json").exists())
        with self.assertRaises(FileExistsError):
            q.create(self.campaign, self.profile, self.store)

    def test_store_lock_covers_qualification(self):
        with r.serial(self.store):
            with self.assertRaisesRegex(ValueError, "Another reference operation"):
                q.session(self.campaign, 1)
        self.assertFalse((self.campaign / "sessions/01").exists())

    def test_supporting_producer_changes_block_new_collection(self):
        with patch.object(r, "producer_inputs", return_value=[{"path": "changed.py", "sha256": "f" * 64}]):
            with self.assertRaisesRegex(ValueError, "producer changed"):
                q.session(self.campaign, 1)
        self.assertFalse((self.campaign / "sessions/01").exists())

    def test_complete_collection_is_durable_and_immediate_repeat_is_refused(self):
        def build(campaign, directory):
            path = directory / "control"; path.write_bytes(b"fixture")
            return path, {"executable_sha256": r.sha(path)}
        before = {"boot_sha256": "a" * 64, "monotonic_ns": 1, "cpu_ticks": 0,
                  "cpu_steal_ticks": 0, "swap_in_pages": 0, "swap_out_pages": 0}
        after = {**before, "monotonic_ns": 100_000_000_000, "cpu_ticks": 1000}
        with patch.object(q, "compile_control", side_effect=build), \
                patch.object(q, "counters", side_effect=[before, after]), \
                patch.object(q, "run_control", side_effect=lambda path, control: sample(control)):
            q.session(self.campaign, 1)
        record = q.verified(q.read(self.campaign / "sessions/01/session.json"))
        self.assertEqual(record["status"], "complete")
        self.assertEqual(len(record["samples"]), 70)
        self.assertEqual(len(q.audit(self.campaign)["sessions"]), 1)
        with self.assertRaisesRegex(ValueError, "quiet interval"):
            q.session(self.campaign, 2)
        self.assertFalse((self.campaign / "sessions/02").exists())

    def test_drift_failure_is_recorded_and_cannot_be_retried_in_place(self):
        self.identity["tools"]["cc"] = "changed"
        with self.assertRaisesRegex(ValueError, "drift"):
            q.session(self.campaign, 1)
        value = q.verified(q.read(self.campaign / "sessions/01/session.json"))
        self.assertEqual(value["status"], "failed")
        with self.assertRaises(FileExistsError):
            q.session(self.campaign, 1)
        with self.assertRaisesRegex(ValueError, "Earlier session failed"):
            q.session(self.campaign, 2)

    def test_interruption_retains_partial_collection(self):
        def build(campaign, directory):
            path = directory / "control"; path.write_bytes(b"fixture")
            return path, {"executable_sha256": r.sha(path)}
        with patch.object(q, "compile_control", side_effect=build), \
                patch.object(q, "counters", return_value={}), \
                patch.object(q, "run_control", side_effect=[sample("integer-mix"), KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt): q.session(self.campaign, 1)
        record = q.verified(q.read(self.campaign / "sessions/01/session.json"))
        self.assertEqual(record["status"], "interrupted")
        self.assertEqual(len(record["samples"]), 1)

    def test_failed_report_cli_exits_nonzero_with_issues(self):
        from crucible_schemes.cli import main
        with patch("sys.argv", ["crucible", "reference-qualification-report", "--campaign", str(self.campaign)]), \
                redirect_stdout(io.StringIO()) as output:
            with self.assertRaises(SystemExit) as error: main()
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(json.loads(output.getvalue())["status"], "not-qualified")


class QualificationInputTests(unittest.TestCase):
    def test_json_rejects_duplicate_nonfinite_and_symlink_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt"
            for contents in ('{"x":1,"x":2}', '{"x":NaN}'):
                path.write_text(contents)
                with self.assertRaises(ValueError): q.read(path)
            alias = Path(directory) / "alias"; alias.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "regular receipt"): q.read(alias)

    def test_linux_scheduling_counters_do_not_double_count_guest_time(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = Path(directory)
            (proc / "stat").write_text("cpu 100 200 300\ncpu0 10 2 3 40 5 6 7 8 1000 2000\n")
            (proc / "vmstat").write_text("pswpin 2\npswpout 3\n")
            (proc / "meminfo").write_text("MemAvailable: 2048 kB\n")
            (proc / "cpuinfo").write_text("processor : 0\ncpu MHz : 2400\n")
            boot = proc / "sys/kernel/random/boot_id"; boot.parent.mkdir(parents=True)
            identity = "12345678-1234-1234-1234-123456789abc"
            boot.write_text(identity)
            result = q.counters(0, proc)
            self.assertEqual(result["cpu_ticks"], 81)
            self.assertEqual(result["cpu_steal_ticks"], 8)
            self.assertEqual(result["available_memory_bytes"], 2 * 1024**2)
            self.assertEqual(result["boot_sha256"], hashlib.sha256(identity.encode()).hexdigest())
            self.assertNotIn(identity, json.dumps(result))

    def test_actual_control_checksum_matches_independent_unsigned_oracle(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory); (path / "controls.c").write_bytes(q.CONTROL_SOURCE.read_bytes())
            executable, _ = q.compile_control(path, path)
            result = subprocess.run([str(executable), "self-test"], env=native.ENV,
                check=True, capture_output=True, timeout=60)
            value, mask = 0x123456789abcdef, (1 << 64) - 1
            for _ in range(1024):
                value ^= value >> 12
                value ^= (value << 25) & mask
                value ^= value >> 27
                value = (value * 2685821657736338717) & mask
            self.assertEqual(json.loads(result.stdout)["checksum"], f"{value:016x}")
            expected = {"memory-4mib": "23a34bba54053b26", "memory-8mib": "ef5194e0b53f3586",
                        "memory-sweep": "bf6e00512b8bda4a", "memory-64mib": "d63580761ef03479"}
            for control in q.CONTROLS:
                first, second = q.run_control(executable, control), q.run_control(executable, control)
                self.assertEqual(first["checksum"], second["checksum"])
                if control in expected:
                    self.assertEqual(first["checksum"], expected[control])
            rejected = subprocess.run([str(executable), "not-a-control"], capture_output=True, timeout=60)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertFalse(rejected.stdout)

    def test_bootstrap_defaults_to_no_change_plan(self):
        script = r.ROOT / "deploy/reference-vm/bootstrap.sh"
        subprocess.run(["bash", "-n", str(script)], check=True, capture_output=True, timeout=10)
        result = subprocess.run(["bash", str(script)], check=True, capture_output=True, timeout=10)
        self.assertIn(b"Prepared setup, not yet executed", result.stdout)


if __name__ == "__main__": unittest.main()

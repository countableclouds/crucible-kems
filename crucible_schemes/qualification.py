"""Operator-run fixed-work qualification; no scheme execution or publication.

A successful campaign is evidence of repeatability for these controls only.
Correctness, representative KEM timings, capacity and publication acceptance
remain separate gates. Receipts are auditable records, not remote attestation.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import time

from . import catalogue as c, reference as r
from .native_v3 import native

FORMAT = "crucible-reference-qualification-v4"
CONTROL_SOURCE = r.ROOT / "instruments/reference-controls-v3.c"
# Keep the v1 sweep in every session and window. Its variation is reported
# separately. Missing samples, wrong work and scheduling failures always block.
WORKING_BYTES = {"integer-mix": 0, "memory-4mib": 1 << 22, "memory-8mib": 1 << 23,
                 "memory-sweep": 1 << 24, "memory-64mib": 1 << 26}
EXPECTED_CHECKSUMS = {"integer-mix": "3cd9ed8e94d25764", "memory-4mib": "23a34bba54053b26",
                      "memory-8mib": "ef5194e0b53f3586", "memory-sweep": "bf6e00512b8bda4a",
                      "memory-64mib": "d63580761ef03479"}
CONTROLS = tuple(WORKING_BYTES)
SPREAD_CONTROLS = ("integer-mix", "memory-4mib", "memory-8mib", "memory-64mib")
V1_LIMITS = {
    "sessions": 3, "minimum_session_gap_seconds": 1800, "minimum_boots": 2,
    "samples_per_control_per_phase": 7, "phases": ["early", "late"],
    "minimum_sample_ns": 50_000_000, "maximum_sample_ns": 60_000_000_000,
    "maximum_session_median_spread": 0.05, "maximum_within_session_drift": 0.05,
    "maximum_cpu_steal_fraction": 0.01, "maximum_swap_pages": 0,
}
V2_POLICY = {**V1_LIMITS,
             "working_bytes": {k: v for k, v in WORKING_BYTES.items() if k != "memory-8mib"},
             "checksums": {k: v for k, v in EXPECTED_CHECKSUMS.items() if k != "memory-8mib"},
             "spread_controls": ["integer-mix", "memory-4mib", "memory-64mib"],
             "diagnostic_spread": ["memory-sweep"]}
V3_POLICY = {**V1_LIMITS, "working_bytes": WORKING_BYTES, "checksums": EXPECTED_CHECKSUMS,
             "spread_controls": list(SPREAD_CONTROLS), "diagnostic_spread": ["memory-sweep"]}
POLICY = {**V3_POLICY, "spread_limits": {"memory-64mib": 0.10}}
SCOPE = (
    "Fixed-work repeatability controls only; not KEM performance, hardware "
    "attestation, a significance test, intrinsic RAM, or application feasibility."
)


def read(path):
    """Bound all persisted JSON consumed by this trusted-operator tool."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError("Qualification file must be a bounded regular receipt")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate qualification JSON key")
            result[key] = value
        return result
    def finite(_):
        raise ValueError("Non-finite JSON")
    with path.open() as stream:
        return json.load(stream, object_pairs_hook=unique, parse_constant=finite)


def seal(value):
    return {**value, "sha256": c.digest(value)}


def verified(value):
    if not isinstance(value, dict) or value.get("sha256") != c.digest(
            {k: v for k, v in value.items() if k != "sha256"}):
        raise ValueError("Qualification receipt identity mismatch")
    return value


def timestamp(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Qualification timestamps require a timezone")
    return result.timestamp()


def create(campaign, profile_path, store, *, previous=None, reason=None):
    campaign = r.durable(campaign)
    store = r.durable(store)
    profile = r.load_profile(profile_path)
    if bool(previous) != bool(reason):
        raise ValueError("A replacement campaign needs both --previous and --reason")
    predecessor = None
    if previous:
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 1000:
            raise ValueError("A replacement campaign needs a brief explicit reason")
        old = load(previous, predecessor=True)
        predecessor = {"campaign_sha256": old["sha256"], "reason": reason}
    with r.serial(store), r.pinned(profile["cpu"]):
        observations = r.check(profile)
        campaign.mkdir(parents=True, exist_ok=False)
        (campaign / "sessions").mkdir()
        # Retain the source: offline inspection does not need the original tree.
        (campaign / "controls.c").write_bytes(CONTROL_SOURCE.read_bytes())
        plan = seal({"format": FORMAT, "created_utc": r.now(),
            "profile": profile, "store": str(store), "policy": POLICY,
            "control_source_sha256": r.sha(campaign / "controls.c"),
            "collector_sha256": r.sha(__file__), "producer_inputs": r.producer_inputs(),
            "previous": predecessor,
            "initial_observations": observations, "scope": SCOPE})
        r.write(campaign / "campaign.json", plan)
    return {"campaign": str(campaign), "sha256": plan["sha256"],
            "status": "awaiting-sessions", "scope": SCOPE}


def load(campaign, *, predecessor=False):
    campaign = Path(campaign)
    plan = verified(read(campaign / "campaign.json"))
    # Earlier rules can document a predecessor. Their receipts cannot
    # qualify a new run or replace a single observation.
    versions = {FORMAT: (POLICY, CONTROL_SOURCE)}
    if predecessor:
        for version, limits in ((1, V1_LIMITS), (2, V2_POLICY), (3, V3_POLICY)):
            versions[f"crucible-reference-qualification-v{version}"] = (
                limits, CONTROL_SOURCE.with_name(f"reference-controls-v{version}.c"))
    policy, program = versions.get(plan.get("format"), (None, None))
    if (policy is None or c.digest(plan.get("policy")) != c.digest(policy)
            or plan.get("scope") != SCOPE or plan.get("control_source_sha256") != r.sha(program)):
        raise ValueError("Unsupported qualification policy or control source")
    profile = verified(plan["profile"])
    if profile.get("format") != r.PROFILE:
        raise ValueError("Unsupported reference profile")
    if r.sha(campaign / "controls.c") != plan["control_source_sha256"]:
        raise ValueError("Qualification control source changed")
    return plan


def counters(cpu, proc=Path("/proc")):
    lines = (proc / "stat").read_text().splitlines()
    fields = next((line.split()[1:] for line in lines if line.startswith(f"cpu{cpu} ")), None)
    if fields is None or len(fields) < 8:
        raise ValueError("CPU scheduling counters unavailable")
    values = [int(x) for x in fields[:8]]
    vm = dict(line.split() for line in (proc / "vmstat").read_text().splitlines())
    boot = (proc / "sys/kernel/random/boot_id").read_text().strip()
    if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", boot):
        raise ValueError("Boot identity unavailable")
    memory = dict(line.split(":", 1) for line in (proc / "meminfo").read_text().splitlines())
    available = memory["MemAvailable"].split()
    if len(available) != 2 or available[1] != "kB":
        raise ValueError("Available-memory accounting unavailable")
    frequency = {}
    cpuinfo = (proc / "cpuinfo").read_text()
    for block in cpuinfo.split("\n\n"):
        fields = dict(line.split(":", 1) for line in block.splitlines() if ":" in line)
        fields = {key.strip(): value.strip() for key, value in fields.items()}
        if fields.get("processor") == str(cpu):
            frequency = {key: fields[key] for key in ("cpu MHz", "BogoMIPS") if key in fields}
    return {"observed_utc": r.now(), "monotonic_ns": time.monotonic_ns(),
        "boot_sha256": hashlib.sha256(boot.encode()).hexdigest(),
        "cpu_ticks": sum(values), "cpu_steal_ticks": values[7],
        "swap_in_pages": int(vm["pswpin"]), "swap_out_pages": int(vm["pswpout"]),
        "available_memory_bytes": int(available[0]) * 1024,
        "load_average": list(os.getloadavg()), "frequency_observations": frequency}


def spread_limit(control, default):
    """Only timing spread has a size-specific limit. CPU time checks stay uniform."""
    return POLICY["spread_limits"].get(control, default)


def control_order(index):
    """Reverse every other round so one workload does not always go first."""
    return CONTROLS if index % 2 == 0 else tuple(reversed(CONTROLS))


def validate_sample(sample, control):
    if not isinstance(sample, dict) or set(sample) != {
            "control", "elapsed_ns", "process_cpu_ns", "checksum", "iterations", "working_bytes"}:
        raise ValueError("Malformed fixed-work sample")
    if sample["control"] != control or control not in CONTROLS:
        raise ValueError("Wrong fixed-work control")
    for key in ("elapsed_ns", "process_cpu_ns"):
        if type(sample[key]) is not int or not 0 < sample[key] <= POLICY["maximum_sample_ns"]:
            raise ValueError("Invalid fixed-work duration")
    if not isinstance(sample["checksum"], str) or not re.fullmatch("[0-9a-f]{16}", sample["checksum"]):
        raise ValueError("Invalid fixed-work checksum")
    if sample["checksum"] != EXPECTED_CHECKSUMS[control]:
        raise ValueError("Deterministic fixed-work output changed")
    expected = (1 << (25 if control == "integer-mix" else 27), WORKING_BYTES[control])
    if (sample["iterations"], sample["working_bytes"]) != expected or any(
            type(sample[key]) is not int for key in ("iterations", "working_bytes")):
        raise ValueError("Fixed-work operation count changed")


def compile_control(campaign, directory):
    executable = directory / "control"
    command = ["cc", "-std=c11", "-O3", "-Wall", "-Wextra", "-Werror",
               str(campaign / "controls.c"), "-o", str(executable)]
    subprocess.run(command, env={**native.ENV, "TMPDIR": str(directory)}, cwd=directory, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)
    return executable, {"command": command, "executable_sha256": r.sha(executable),
                        "temporary_directory": str(directory)}


def run_control(executable, control):
    result = subprocess.run([str(executable), control], env=native.ENV,
        cwd=executable.parent, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=60)
    if len(result.stdout) > 4096:
        raise ValueError("Oversized control output")
    sample = json.loads(result.stdout)
    validate_sample(sample, control)
    return sample


def session(campaign, number):
    """One fresh session; an existing slot is never retried or overwritten."""
    campaign = r.durable(campaign)
    plan = load(campaign)
    if type(number) is not int or not 1 <= number <= POLICY["sessions"]:
        raise ValueError("Session number outside the declared campaign")
    if (plan["collector_sha256"] != r.sha(__file__) or
            plan["control_source_sha256"] != r.sha(CONTROL_SOURCE) or
            plan["producer_inputs"] != r.producer_inputs()):
        raise ValueError("Qualification producer changed; start a new explicit campaign")
    with r.serial(plan["store"]), r.pinned(plan["profile"]["cpu"]):
        directory = campaign / "sessions" / f"{number:02d}"
        if number > 1:
            earlier = verified(read(campaign / "sessions" / f"{number-1:02d}" / "session.json"))
            if earlier["status"] != "complete":
                raise ValueError("Earlier session failed; preserve it and create an explicit replacement campaign")
            if datetime.now(timezone.utc).timestamp() - timestamp(earlier["finished_utc"]) < POLICY["minimum_session_gap_seconds"]:
                raise ValueError("Sessions must be separated by the declared quiet interval")
        directory.mkdir(exist_ok=False)
        state = {"format": FORMAT + "-session", "campaign_sha256": plan["sha256"],
            "number": number, "started_utc": r.now(), "status": "running", "samples": []}
        r.write(directory / "session.json", seal(state))
        try:
            state["machine_before"] = r.check(plan["profile"])
            executable, state["build"] = compile_control(campaign, directory)
            # Compilation and profile hashing finish before scheduling counters
            # bracket the actual control collection.
            state["before"] = counters(plan["profile"]["cpu"])
            for phase in POLICY["phases"]:
                for index in range(POLICY["samples_per_control_per_phase"]):
                    for control in control_order(index):
                        sample = run_control(executable, control)
                        state["samples"].append({"phase": phase, "index": index, **sample})
                        r.write(directory / "session.json", seal(state))
            state["after"] = counters(plan["profile"]["cpu"])
            state["machine_after"] = r.check(plan["profile"])
            if r.sha(executable) != state["build"]["executable_sha256"]:
                raise ValueError("Control executable changed during collection")
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="interrupted" if isinstance(error, (KeyboardInterrupt, SystemExit)) else "failed",
                         error_type=type(error).__name__)
            raise
        finally:
            state["finished_utc"] = r.now()
            r.write(directory / "session.json", seal(state))
    return {"session": number, "status": "complete", "scope": SCOPE}


def assess_window(record, number, seen_checksums):
    """Recompute fixed-work and scheduling checks for a single measured interval."""
    issues, diagnostics = [], []
    schedule = [(phase, index, control) for phase in POLICY["phases"]
                for index in range(POLICY["samples_per_control_per_phase"]) for control in control_order(index)]
    expected, seen, summaries = set(schedule), set(), {}
    for sample in record["samples"]:
        key = (sample["phase"], sample["index"], sample["control"])
        if key not in expected or key in seen or type(sample["index"]) is not int:
            raise ValueError("Duplicate or unexpected fixed-work sample")
        seen.add(key)
        validate_sample({k: v for k, v in sample.items() if k not in ("phase", "index")}, sample["control"])
        previous = seen_checksums.setdefault(sample["control"], sample["checksum"])
        if previous != sample["checksum"]:
            raise ValueError("Deterministic fixed-work output changed")
        if sample["elapsed_ns"] < POLICY["minimum_sample_ns"]:
            issues.append(f"session-{number}:{sample['control']}:control-too-short")
    if seen != expected:
        raise ValueError("Incomplete fixed-work sample schedule")
    if [(s["phase"], s["index"], s["control"]) for s in record["samples"]] != schedule:
        raise ValueError("Incorrect fixed-work sample order")
    for control in CONTROLS:
        values = [s["elapsed_ns"] for s in record["samples"] if s["control"] == control]
        phases = {p: statistics.median([s["elapsed_ns"] for s in record["samples"]
                  if s["control"] == control and s["phase"] == p]) for p in POLICY["phases"]}
        process_shares = {}
        for phase in POLICY["phases"]:
            chunk = [s for s in record["samples"] if s["control"] == control and s["phase"] == phase]
            cpu = sum(s["process_cpu_ns"] for s in chunk)
            wall = sum(s["elapsed_ns"] for s in chunk)
            process_shares[phase] = cpu / wall
            if abs(cpu - wall) / wall > POLICY["maximum_within_session_drift"]:
                issues.append(f"session-{number}:{control}:{phase}:process-wall-mismatch")
        median = statistics.median(values)
        drift = abs(phases["early"] - phases["late"]) / median
        summaries[control] = {"median_ns": median, "min_ns": min(values),
            "max_ns": max(values), "samples": len(values), "phase_medians_ns": phases,
            "process_cpu_shares": process_shares, "within_session_drift": drift}
        if drift > spread_limit(control, POLICY["maximum_within_session_drift"]):
            target = issues if control in SPREAD_CONTROLS else diagnostics
            target.append(f"session-{number}:{control}:phase-drift")
    steal, deltas, scheduling_issues = scheduling(record["before"], record["after"], f"session-{number}")
    return summaries, steal, deltas, issues + scheduling_issues, diagnostics


def scheduling(before, after, label):
    """Check an uninterrupted interval on the selected CPU."""
    issues = []
    for point in (before, after):
        if (not isinstance(point["boot_sha256"], str) or
                not re.fullmatch("[0-9a-f]{64}", point["boot_sha256"]) or
                type(point["monotonic_ns"]) is not int or point["monotonic_ns"] < 0):
            raise ValueError("Invalid boot or monotonic identity")
    if before["boot_sha256"] != after["boot_sha256"] or after["monotonic_ns"] <= before["monotonic_ns"]:
        raise ValueError("Session spans a reboot or invalid monotonic interval")
    deltas = {}
    for key in ("cpu_ticks", "cpu_steal_ticks", "swap_in_pages", "swap_out_pages"):
        if any(type(point[key]) is not int or point[key] < 0 for point in (before, after)):
            raise ValueError("Invalid scheduling counter")
        deltas[key] = after[key] - before[key]
        if deltas[key] < 0:
            raise ValueError("Scheduling counter reset during session")
    if deltas["cpu_ticks"] <= 0 or deltas["cpu_steal_ticks"] > deltas["cpu_ticks"]:
        raise ValueError("Invalid CPU scheduling interval")
    steal = deltas["cpu_steal_ticks"] / deltas["cpu_ticks"]
    if steal > POLICY["maximum_cpu_steal_fraction"]:
        issues.append(f"{label}:cpu-steal")
    if deltas["swap_in_pages"] + deltas["swap_out_pages"] > POLICY["maximum_swap_pages"]:
        issues.append(f"{label}:paging")
    return steal, deltas, issues


def audit(campaign):
    """Read every planned slot, preserving failed attempts and raw observations."""
    campaign = Path(campaign)
    plan = load(campaign)
    issues, diagnostics, sessions, seen_checksums = [], [], [], {}
    allowed = {f"{i:02d}" for i in range(1, POLICY["sessions"] + 1)}
    if any(path.name not in allowed for path in (campaign / "sessions").iterdir()):
        raise ValueError("Unexpected qualification session; do not select a successful subset")
    for number in range(1, POLICY["sessions"] + 1):
        directory = campaign / "sessions" / f"{number:02d}"
        if not directory.exists():
            issues.append(f"session-{number}:missing")
            continue
        if not (directory / "session.json").exists():
            issues.append(f"session-{number}:missing-receipt")
            continue
        record = verified(read(directory / "session.json"))
        if record.get("campaign_sha256") != plan["sha256"] or record.get("number") != number or record.get("format") != FORMAT + "-session":
            raise ValueError("Session belongs to a different campaign")
        if record.get("status") != "complete":
            issues.append(f"session-{number}:{record.get('status')}")
            continue
        if timestamp(record["finished_utc"]) < timestamp(record["started_utc"]):
            raise ValueError("Session clock moved backwards")
        if directory.is_symlink() or r.sha(directory / "control") != record["build"]["executable_sha256"]:
            raise ValueError("Retained control executable identity mismatch")
        summaries, steal, deltas, window_issues, observed = assess_window(record, number, seen_checksums)
        issues.extend(window_issues)
        diagnostics.extend(observed)
        sessions.append({"number": number, "started_utc": record["started_utc"],
            "finished_utc": record["finished_utc"], "boot_sha256": record["before"]["boot_sha256"],
            "controls": summaries, "cpu_steal_fraction": steal, "counter_deltas": deltas,
            "control_sha256": record["build"]["executable_sha256"],
            "receipt_sha256": record["sha256"]})
    comparisons = {}
    if len(sessions) == POLICY["sessions"]:
        if len({s["control_sha256"] for s in sessions}) != 1:
            issues.append("control-program-changed")
        if len({s["boot_sha256"] for s in sessions}) < POLICY["minimum_boots"]:
            issues.append("reboot-not-observed")
        for left, right in zip(sessions, sessions[1:]):
            if timestamp(right["started_utc"]) - timestamp(left["finished_utc"]) < POLICY["minimum_session_gap_seconds"]:
                issues.append("sessions-too-close")
        for control in CONTROLS:
            medians = [s["controls"][control]["median_ns"] for s in sessions]
            spread = (max(medians) - min(medians)) / statistics.median(medians)
            phase_medians = [value for session in sessions
                             for value in session["controls"][control]["phase_medians_ns"].values()]
            phase_spread = (max(phase_medians) - min(phase_medians)) / statistics.median(phase_medians)
            comparisons[control] = {"session_medians_ns": medians, "relative_spread": spread,
                                    "phase_medians_ns": phase_medians, "phase_relative_spread": phase_spread}
            target = issues if control in SPREAD_CONTROLS else diagnostics
            limit = spread_limit(control, POLICY["maximum_session_median_spread"])
            if phase_spread > limit:
                target.append(control + ":between-phase-spread")
            if spread > limit:
                target.append(control + ":between-session-spread")
    return {"format": FORMAT + "-assessment", "campaign_sha256": plan["sha256"],
        "profile_sha256": plan["profile"]["sha256"], "policy": POLICY,
        "status": "controls-repeatable" if not issues else "not-qualified",
        "issues": sorted(set(issues)), "diagnostics": sorted(set(diagnostics)),
        "sessions": sessions, "comparisons": comparisons,
        "official_reference_ready": False, "scope": SCOPE,
        "remaining_gates": ["reviewed native conformance", "representative KEM and build capacity pilot",
            "matched published-implementation anchors", "evidence backup/restore",
            "independent publication bridge and receiver validation"]}

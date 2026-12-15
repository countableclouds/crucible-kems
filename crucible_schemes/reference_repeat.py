"""Repeat each native timing in five rounds before a reference comparison.

Only the trusted collector can invoke workers. Offline review reconstructs
the check from numeric observations and the audited primary measurements.
Nothing here replaces or rescales a timing in a published series.
"""
from pathlib import Path
from statistics import median
import time

from . import catalogue as c, qualification as q, reference as r
from .native_v3 import native
from .publication import TimingReviewRequired
from .timing_quality import OPERATIONS

FORMAT = "crucible-reference-repeat-v1"
ROUNDS = 5
TRIALS = 20
WARMUPS = 3
OUTPUTS = {"keygen": ("public_key", "private_key"),
           "encapsulate": ("ciphertext", "shared_secret"),
           "decapsulate": ("shared_secret",)}
POLICY = {"format": FORMAT, "rounds": ROUNDS, "trials": TRIALS, "warmups": WARMUPS,
          "order": list(OPERATIONS), "maximum_ratio": 1.25, "hold_at_changed_operations": 2}


def targets(report, resources):
    """Use only the rebuilt report. Match the ordered binary and configuration."""
    batch = c.read(report / "batch.json")
    settings = c.read(report / "measurement-settings.json", limit=128_000_000)
    for row, run, entry in zip(resources["configurations"], settings["runs"], batch["entries"], strict=True):
        record = run["native"]
        identifier = row["configuration"]
        if (run["configuration"] != identifier or entry["configuration"] != identifier
                or record["sampling"] != native.sampling(ROUNDS, WARMUPS, TRIALS, 5)):
            raise ValueError("Unexpected reference timing layout")
        primary = row["native_evidence"][0]["computation"]
        yield {"id": identifier, "request": entry["request_sha256"],
               "binary": record["build"]["binary_sha256"], "sizes": row["sizes_bytes"],
               "medians": [primary[op]["duration_ns"]["median"] for op in OPERATIONS]}


def _worker(root, item):
    # Never use an untrusted path from an archive to find an executable.
    # These are the locally built binaries of this exact first attempt.
    identifier = item["id"]
    folder = f"attempts/measurements/{item['request']}/attempt-0001/runs/{identifier}"
    binary = c.local_file(root, folder + "/build/kem-runner")
    package = binary.parent.parent / "package"
    if package.resolve() != package or not package.is_dir() or r.sha(binary) != item["binary"]:
        raise ValueError("Local reference binary or package changed")
    outcome, raw = native.worker(binary, package, ["timing", identifier, str(WARMUPS), str(TRIALS)])
    return _samples(outcome, raw, item["sizes"])


def _samples(outcome, raw, sizes):
    """Capacity checks alone cannot show that a complete encoding was produced."""
    events, invalid = native.parse_output(raw)
    if outcome["status"] != "complete" or invalid or not native.schedule(events, WARMUPS, TRIALS):
        raise ValueError("Incomplete repeat worker")
    samples = []
    for event in events[2:]:
        decapsulation = event["operation"] == "decapsulate"
        if (event["status"] or not event["lengths_valid"] or event["agreement_checked"] != decapsulation
                or (decapsulation and event["agreement"] is not True)):
            raise ValueError("Invalid exchange in repeat worker")
        if any(event["lengths"][name] != sizes[name] for name in OUTPUTS[event["operation"]]):
            raise ValueError("Unexpected output length in repeat worker")
        if event["phase"] == "measured":
            samples.append(event["duration_ns"])
    return samples


def measure(root, profile, planned, preparation):
    """Called once, directly after a successful collection, under the original lock and affinity."""
    dest = root / "evidence" / "repeat"
    dest.mkdir()
    for number in range(1, ROUNDS + 1):
        r.check(profile)
        before = q.counters(profile["cpu"])
        rows = []
        for item in planned:
            start = time.monotonic_ns()
            samples = _worker(root, item)
            rows.append([item["request"], start, time.monotonic_ns(), samples])
        after = q.counters(profile["cpu"])
        r.check(profile)
        r.write(dest / f"{number}.json", q.seal({"format": FORMAT, "round": number, "before": before,
                "after": after, "preparation_sha256": preparation, "plan_sha256": c.digest(planned),
                "rows": rows}))


def _round(record, number, previous, planned, preparation):
    before, after = record["before"], record["after"]
    if (record["format"] != FORMAT or type(record["round"]) is not int or record["round"] != number
            or record["preparation_sha256"] != preparation or record["plan_sha256"] != c.digest(planned)
            or len(record["rows"]) != len(planned)
            or before["boot_sha256"] != previous["boot_sha256"]
            or before["monotonic_ns"] <= previous["monotonic_ns"]
            or any(before[k] < previous[k] for k in ("cpu_ticks", "cpu_steal_ticks"))
            or any(before[k] != previous[k] for k in ("swap_in_pages", "swap_out_pages"))):
        raise ValueError("Wrong repeat round, machine or order")
    _, _, issues = q.scheduling(before, after, f"repeat-{number}")
    if issues:
        raise ValueError("Unstable repeat interval: " + ", ".join(issues))
    tick = before["monotonic_ns"]
    for item, (request, start, stop, samples) in zip(planned, record["rows"], strict=True):
        if (request != item["request"] or type(start) is not int or type(stop) is not int
                or not tick <= start < stop <= after["monotonic_ns"]
                or type(samples) is not list or len(samples) != TRIALS * len(OPERATIONS)
                or any(type(v) is not int or v < 0 for v in samples) or sum(samples) > stop - start):
            raise ValueError("Missing, reordered or invalid repeat samples")
        tick = stop
    return after


def compare(planned, rounds):
    """Flag every change larger than 1.25x in either direction. Never choose the faster run."""
    alerts, holds = [], []
    for index, item in enumerate(planned):
        observed = [value for block in rounds for value in block["rows"][index][3]]
        changed = {}
        for offset, (op, primary) in enumerate(zip(OPERATIONS, item["medians"], strict=True)):
            check = median(observed[offset::len(OPERATIONS)])
            if min(primary, check) <= 0:
                raise ValueError("Unresolved repeat timing")
            if max(check, primary) > POLICY["maximum_ratio"] * min(check, primary):
                changed[op] = [primary, check]
        if changed:
            alerts.append({"request": item["request"], "medians_ns": changed})
        if len(changed) >= POLICY["hold_at_changed_operations"]:
            holds.append(item["request"])
    if holds:
        raise TimingReviewRequired("Multiple operations changed by more than 1.25x: " + ", ".join(holds))
    return alerts


def audit(evidence, planned, previous, preparation):
    dest = Path(evidence) / "repeat"
    names = [f"{n}.json" for n in range(1, ROUNDS + 1)]
    if dest.is_symlink() or not dest.is_dir() or sorted(p.name for p in dest.iterdir()) != names:
        raise ValueError("Expected all five repeat rounds and no other attempts")
    rounds = []
    for number, name in enumerate(names, 1):
        record = q.verified(c.read(c.local_file(dest, name)))
        previous = _round(record, number, previous, planned, preparation)
        rounds.append(record)
    return {"format": FORMAT, "plan_sha256": c.digest(planned), "settings": len(planned),
            "measured_calls": len(planned) * ROUNDS * TRIALS * len(OPERATIONS),
            "rounds": [x["sha256"] for x in rounds], "review": compare(planned, rounds)}

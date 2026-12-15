"""Reviewed catalogue and stable machine requirements for one comparison.

Only the frozen protocol bindings determine the route. Neither the runner's
CPU label nor a producer-supplied result is an approval. Nothing here writes
to the website or runs code from benchmark archives.
"""
import statistics
from pathlib import Path

from . import catalogue as c, publication as pub, qualification as q, reference as ref
from . import reference_capabilities as caps, reference_repeat as repeat

FORMAT = "crucible-reference-cohort-v1"
PREPARATION = ("evaluate_on_ci.py", "prepare_hqc_source.py", "prepare_mceliece_source.py",
               "check_liboqs.py")


def checked_routes(policy, bindings):
    if (not isinstance(policy, dict) or set(policy) != {"format", "profile_sha256", "routes"}
            or policy["format"] != FORMAT or type(policy["routes"]) is not list
            or not 1 <= len(policy["routes"]) <= 64):
        raise ValueError("Invalid comparison policy")
    routes = {}
    for row in policy["routes"]:
        key = row["key"]
        if key in routes or key not in bindings:
            raise ValueError("Missing or duplicate comparison route")
        binding = bindings[key]
        if type(row["profiles"]) is not int or row != {
                "key": binding["scheme_id"] + "@" + binding["version"],
                "profiles": len(binding["profiles"]), "binding_sha256": c.digest(binding)}:
            raise ValueError("Reviewed scheme, implementation or profile mapping differs")
        routes[key] = binding
    return routes


def plan():
    """Resolve every approved profile. Ordinary CI bindings stay unchanged."""
    extra = pub.validate_registry(c.read(c.ROOT / "publication/reference-additions.json"))
    registry = pub.validate_registry({"format": pub.REGISTRY, "bindings": pub.registry() + extra})
    policy = c.read(c.ROOT / "publication/reference-cohort.json")
    keys = {row["key"] for row in policy["routes"]}
    bindings = {}
    for row in registry:
        key = row["website_scheme"] + "@" + row["website_version"]
        if key in keys:
            bindings[key] = pub.resolve(row)
    routes = checked_routes(policy, bindings)
    producers = ref.producer_inputs()
    measurement = caps.contract(policy["profile_sha256"], c.digest(producers))
    recipes = {name: ref.sha(c.ROOT / "scripts" / name) for name in PREPARATION}
    document = q.seal({"format": FORMAT + "-plan", "policy": policy, "measurement": measurement,
                       "controls": q.POLICY, "repeat": repeat.POLICY, "recipes": recipes})
    return document, routes


def qualified(directory, document):
    """Rebuild the assessment. Never accept a status string in place of receipts."""
    directory = Path(directory)
    initial = q.load(directory)
    measurement = document["measurement"]
    if (initial["profile"]["sha256"] != measurement["profile_sha256"]
            or c.digest(initial["producer_inputs"]) != measurement["measurement_producer_sha256"]
            or initial["collector_sha256"] != ref.sha(q.__file__)
            or initial["control_source_sha256"] != ref.sha(q.CONTROL_SOURCE)):
        raise ValueError("Qualification must use the reviewed machine, producer and control program")
    assessment = q.audit(directory)
    if assessment["status"] != "controls-repeatable" or assessment["issues"]:
        raise ValueError("Fixed-work qualification is incomplete or unstable: " + ", ".join(assessment["issues"]))
    return initial, assessment


def check_attempts(check, window):
    """All observations must originate inside the bracket, on the first attempt."""
    start = q.timestamp(window["operation_start"])
    end = q.timestamp(window["operation_finish"])
    if not q.timestamp(window["started_utc"]) <= start <= end <= q.timestamp(window["finished_utc"]):
        raise ValueError("Operation interval must fall between the fixed-work checks")
    attempts = check["collection"]
    if not attempts or len(attempts) != check["configurations"]:
        raise ValueError("Missing reference observations")
    for row in attempts:
        left, right = q.timestamp(row["started_utc"]), q.timestamp(row["finished_utc"])
        if (row["reused"] is not False or type(row["selected_attempt"]) is not int
                or row["selected_attempt"] != 1 or not start <= left <= right <= end):
            raise ValueError("Cached, repeated or unbracketed measurements are ineligible")
        start = right


def stability(windows, routes, qualification, checksums):
    """Apply the per-control drift limits and shared scheduling checks to the entire run.

    Qualification checks the machine on different boots. The run itself must
    use one boot. The cross-route check catches slow drift that could escape
    individually stable before/after windows. Keep all observations on failure.
    """
    if [row["key"] for row in windows] != list(routes):
        raise ValueError("The comparison must cover every scheme once in the declared order")
    observations = {name: [] for name in q.CONTROLS}
    previous_end = q.timestamp(qualification["sessions"][-1]["finished_utc"])
    boot, previous_tick = None, -1
    summaries, issues, diagnostics = [], [], []
    for number, row in enumerate(windows, 1):
        q.verified(row)
        before, after = row["before"], row["after"]
        begin, end = q.timestamp(row["started_utc"]), q.timestamp(row["finished_utc"])
        if (row.get("status") != "complete" or begin < previous_end or end < begin
                or before["monotonic_ns"] <= previous_tick):
            raise ValueError("Missing, unordered or overlapping measurement windows")
        boot = boot or before["boot_sha256"]
        if boot != before["boot_sha256"]:
            raise ValueError("Machine rebooted during comparison")
        controls, steal, deltas, alerts, observed = q.assess_window(row, number, checksums)
        for name in q.CONTROLS:
            observations[name].extend(controls[name]["phase_medians_ns"].values())
        issues.extend(alerts)
        diagnostics.extend(observed)
        summaries.append({"key": row["key"], "controls": controls, "cpu_steal_fraction": steal,
                          "counter_deltas": deltas, "window_sha256": row["sha256"]})
        previous_end, previous_tick = end, after["monotonic_ns"]
    differences = {}
    for name, medians in observations.items():
        baseline = qualification["comparisons"][name]["phase_medians_ns"]
        values = [*baseline, *medians]
        change = (max(values) - min(values)) / statistics.median(values)
        differences[name] = change
        if change > q.spread_limit(name, q.POLICY["maximum_session_median_spread"]):
            target = issues if name in q.SPREAD_CONTROLS else diagnostics
            target.append(name + ":between-route-spread")
    return {"status": "unstable" if issues else "stable", "issues": issues,
            "diagnostics": sorted(set(diagnostics)), "relative_spread": differences, "windows": summaries}

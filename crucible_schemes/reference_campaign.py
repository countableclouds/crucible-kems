"""Operator workflow for an entire reviewed reference cohort.

Use a trusted checkout and a durable workspace on the measurement host.
Transfer the evidence directory to a clean reader and use 'audit' on that
copy before proposing one website release. There is no live upload mode.
"""
import argparse
import json
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import zipfile

from . import catalogue as c, implementations, publication, qualification as q, reference as r
from . import reference_capabilities as caps, reference_cohort as cohort, reference_repeat as repeat, workflow

FORMAT = "crucible-reference-campaign-v4"


def _check_source(commit):
    if not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Specify the exact reviewed source commit")
    # The isolated worker may run an exported source archive. A reader
    # checkout must match both the declared commit and measured source hashes.
    if (c.ROOT / ".git").exists():
        def git(*args):
            return subprocess.check_output(["git", "-C", str(c.ROOT), *args],
                                           text=True, timeout=30).strip()
        if git("rev-parse", "HEAD") != commit or git("status", "--porcelain"):
            raise ValueError("Use a clean checkout of the reviewed commit")


def _pin(path, plan):
    profile = r.load_profile(path)
    if profile["sha256"] != plan["measurement"]["profile_sha256"]:
        raise ValueError("Machine profile differs from the reviewed comparison policy")
    return profile


def _requests(binding, profile, mapping):
    """Freeze the complete configured route, including library/header identities."""
    definition = c.construction(binding["scheme"], binding["release"])
    implementation = implementations.select(definition, binding["implementation"]["id"])
    rows, _ = workflow.choose(definition)
    paths, _ = workflow.dependencies(rows, implementation, dependency_map=mapping)
    producers = r.producer_inputs()
    return [r.request(definition, implementation, row,
                      r.dependency_identity(paths[row["id"]], row, implementation["backend"]),
                      profile, producers, "rss")["sha256"] for row in rows]


def build_plan(root, profile, commit):
    if not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Specify the exact reviewed source commit")
    plan, routes = cohort.plan()
    declared = _pin(profile, plan)
    builds = {}
    for key, binding in routes.items():
        mapping = root / "build" / key / "selected-dependencies.json"
        builds[key] = {"dependency_map_sha256": r.sha(mapping),
                       "requests": _requests(binding, declared, mapping)}
    return q.seal({"format": FORMAT + "-preparation", "source_commit": commit, "plan": plan, "builds": builds})


def prepare(root, profile, commit):
    """Build before the timed window. Reuse only this run's identical local libraries."""
    from scripts import evaluate_on_ci
    _check_source(commit)
    root = r.durable(root)
    plan, routes = cohort.plan()
    declared = _pin(profile, plan)
    root.mkdir(parents=True, exist_ok=True)
    with r.serial(root):
        with r.pinned(declared["cpu"]):
            r.check(declared)
        prior = root / "preparation.json"
        if prior.exists():
            if q.verified(q.read(prior)) != build_plan(root, profile, commit):
                raise ValueError("Prepared source or dependencies changed; retain this workspace and start a new one")
            return {"status": "unchanged", "builds": 0, "plan_sha256": plan["sha256"]}
        (root / "build").mkdir(exist_ok=False)
        built = {}
        for key, binding in routes.items():
            args = SimpleNamespace(scheme=binding["scheme"], release=binding["release"],
                                   implementation=binding["implementation"]["id"],
                                   configurations="", shared_dependencies=None)
            evaluate_on_ci.prepare(args, root / "build" / key, built=built)
        with r.pinned(declared["cpu"]):
            r.check(declared)
        record = build_plan(root, profile, commit)
        if record["plan"] != plan:
            raise ValueError("Source changed during preparation")
        r.write(prior, record)
    return {"status": "prepared", "builds": len(routes), "plan_sha256": plan["sha256"]}


def _phase(control, name, record, path):
    for index in range(q.POLICY["samples_per_control_per_phase"]):
        for kind in q.control_order(index):
            sample = q.run_control(control, kind)
            record["samples"].append({"phase": name, "index": index, **sample})
            r.write(path, q.seal(record))


def _one(root, evidence, key, binding, profile, program, plan):
    directory = evidence / key
    directory.mkdir()
    path = directory / "window.json"
    state = {"format": FORMAT + "-window", "key": key, "plan_sha256": plan["sha256"],
             "status": "running", "samples": [], "started_utc": r.now()}
    r.write(path, q.seal(state))
    try:
        cpu = profile["cpu"]
        state["control_sha256"] = r.sha(program)
        state["machine_before"] = r.check(profile)
        state["before"] = q.counters(cpu)
        _phase(program, "early", state, path)
        state["operation_start"] = r.now()
        result = r.evaluate(
            binding["scheme"], directory / "report",
            store=root / "attempts", profile_path=evidence / "profile.json",
            release=binding["release"], implementation=binding["implementation"]["id"],
            dependency_map=root / "build" / key / "selected-dependencies.json", memory_mode="rss")
        state["operation_finish"] = r.now()
        _phase(program, "late", state, path)
        state["after"] = q.counters(cpu)
        state["machine_after"] = r.check(profile)
        batch = c.read(directory / "report" / "batch.json")
        if (result["status"] != "complete" or result["reused"] != 0
                or result["measured"] != len(binding["profiles"])
                or [entry["request_sha256"] for entry in batch["entries"]] != plan["builds"][key]["requests"]):
            raise ValueError("Incomplete, reused or changed measurement route")
        state["inventory_sha256"] = r.sha(directory / "report/inventory.json")
        state["status"] = "complete"
    except BaseException as exc:
        state.update(status="failed", error_type=type(exc).__name__)
        raise
    finally:
        state["finished_utc"] = r.now()
        r.write(path, q.seal(state))


def collect(root, profile, qualification):
    """One fresh serial run. Never mix an old success with a new batch."""
    root = r.durable(root)
    qualification = r.durable(qualification)
    plan, routes = cohort.plan()
    declared = _pin(profile, plan)
    original, assessment = cohort.qualified(qualification, plan)
    if qualification == root or qualification.is_relative_to(root / "evidence"):
        raise ValueError("Qualification must be separate from the collection output")
    if original["profile"] != declared or Path(original["store"]) != root:
        raise ValueError("Qualification belongs to a different machine or measurement store")
    evidence = root / "evidence"
    with r.serial(root), r.pinned(declared["cpu"]):
        prepared = q.verified(q.read(root / "preparation.json"))
        commit = prepared["source_commit"]
        _check_source(commit)
        if prepared["plan"] != plan or prepared != build_plan(root, profile, commit):
            raise ValueError("Prepared plan differs; keep old attempts and start a separate workspace")
        if evidence.exists():
            # A repeated command is a no-op only after a complete re-audit.
            return {"status": "unchanged", "measurements_executed": 0,
                    "audit_sha256": audit(evidence, commit)["sha256"]}
        r.check(declared)
        (root / "attempts").mkdir(exist_ok=False)
        evidence.mkdir()
        r.write(evidence / "preparation.json", prepared)
        r.write(evidence / "profile.json", declared)
        shutil.copytree(qualification, evidence / "qualification")
        r.write(evidence / "assessment.json", assessment)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            program, build = q.compile_control(qualification, Path(tmp))
            if build["executable_sha256"] != assessment["sessions"][0]["control_sha256"]:
                raise ValueError("Collection control differs from qualification")
            shutil.copyfile(program, evidence / "control")
            r.write(evidence / "control.json", build)
            for key, binding in routes.items():
                _one(root, evidence, key, binding, declared, program, prepared)
                if r.sha(program) != build["executable_sha256"]:
                    raise ValueError("Fixed-work program changed during collection")
        if build_plan(root, profile, commit) != prepared:
            raise ValueError("Prepared inputs changed during collection")
        # Only the original, trusted collection process can launch repeat
        # workers. A restored, cached or partial campaign can only be read.
        value, planned = _primary(evidence, commit)
        repeat.measure(root, declared, planned, value["preparation_sha256"])
        return _finish(evidence, value, planned)


def _archive(source, out):
    """Package only public data and the audited inventory, never build directories."""
    inventory = c.read(source / "inventory.json")
    with zipfile.ZipFile(out, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        def add(name, raw):
            info = zipfile.ZipInfo("report/" + name, (2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw)
        add("inventory.json", (source / "inventory.json").read_bytes())
        for row in inventory["files"]:
            member = c.local_file(source, row["path"])
            if r.sha(member) != row["sha256"] or member.stat().st_size != row["bytes"]:
                raise ValueError("Audited inventory changed during packaging")
            add(row["path"], member.read_bytes())
    publication.check_archive_limits(out)
    return {"archive_sha256": r.sha(out), "archive_bytes": out.stat().st_size}


def _primary(evidence, commit, output=None):
    """Repeat raw receipt validation and graph generation without a native worker."""
    evidence = Path(evidence)
    _check_source(commit)
    plan, routes = cohort.plan()
    preparation = q.verified(q.read(evidence / "preparation.json"))
    if preparation["source_commit"] != commit:
        raise ValueError("Reader commit differs from the declared source")
    if (preparation["format"] != FORMAT + "-preparation" or preparation["plan"] != plan
            or set(preparation["builds"]) != set(routes)):
        raise ValueError("Re-audit requires the exact cohort and producer source")
    declared = _pin(evidence / "profile.json", plan)
    qualification, assessment = cohort.qualified(evidence / "qualification", plan)
    if qualification["profile"] != declared or q.read(evidence / "assessment.json") != assessment:
        raise ValueError("Qualification assessment differs from raw evidence")
    sample_receipt = q.read(evidence / "qualification/sessions/01/session.json")
    checksums = {row["control"]: row["checksum"] for row in sample_receipt["samples"]}
    windows = [q.verified(q.read(evidence / key / "window.json")) for key in routes]
    digest = q.read(evidence / "control.json")["executable_sha256"]
    if (not implementations.SHA.fullmatch(digest) or r.sha(evidence / "control") != digest
            or digest != assessment["sessions"][0]["control_sha256"]
            or any(x["control_sha256"] != digest for x in windows)):
        raise ValueError("Different fixed-work programs in the comparison")
    quality = cohort.stability(windows, routes, assessment, checksums)
    if quality["issues"]:
        raise ValueError("Measurement window failed: " + ", ".join(quality["issues"]))
    reports, planned = [], []
    if output is not None:
        output = Path(output)
        output.mkdir(parents=True, exist_ok=False)
    for (key, binding), window in zip(routes.items(), windows):
        source = evidence / key / "report"
        if (window["format"] != FORMAT + "-window" or window["plan_sha256"] != preparation["sha256"]
                or r.sha(source / "inventory.json") != window["inventory_sha256"]):
            raise ValueError("Measurement window differs from its prepared request")
        with tempfile.TemporaryDirectory() as tmp:
            rebuilt = Path(tmp) / "report"
            audit_row = caps.audit_candidate(source, rebuilt, binding=binding, measurement=plan["measurement"])
            batch = c.read(rebuilt / "batch.json")
            if (batch["profile"] != declared or
                    [row["request_sha256"] for row in audit_row["collection"]] != preparation["builds"][key]["requests"]):
                raise ValueError("Measurement requests differ from preparation")
            cohort.check_attempts(audit_row, window)
            # Controls measure the surrounding machine. Separately test the
            # workers within each level for the original timing anomalies.
            resources = c.read(rebuilt / "resources.json", limit=128_000_000)
            publication.check_timings(resources, [x["configuration"] for x in binding["profiles"]])
            planned.extend(repeat.targets(rebuilt, resources))
            if r.sha(source / "resources.json") != r.sha(rebuilt / "resources.json"):
                raise ValueError("Measured graph differs from independent offline reconstruction")
            row = {"key": key, "binding": binding, "resources_sha256": r.sha(rebuilt / "resources.json"),
                   "inventory_sha256": r.sha(rebuilt / "inventory.json"), "window": window}
            if output is not None:
                row.update(_archive(rebuilt, output / (key + ".zip")))
            reports.append(row)
    return {"format": FORMAT + "-audit", "plan": plan, "source_commit": commit,
            "preparation_sha256": preparation["sha256"], "qualification": assessment,
            "quality": quality, "reports": reports, "publication_authorized": False}, planned


def _finish(evidence, value, planned):
    last = value["reports"][-1]["window"]["after"]
    checked = repeat.audit(evidence, planned, last, value["preparation_sha256"])
    return q.seal({**value, "repeat": checked, "status": "ready-for-review"})


def audit(evidence, commit, output=None):
    value = _finish(evidence, *_primary(evidence, commit, output))
    if output is not None:
        r.write(output / "candidate.json", value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan")
    for name in ("prepare", "collect"):
        child = sub.add_parser(name)
        child.add_argument("--root", required=True, type=Path)
        child.add_argument("--profile", required=True, type=Path)
        if name == "collect":
            child.add_argument("--qualification", required=True, type=Path)
        else:
            child.add_argument("--source-commit", required=True)
    child = sub.add_parser("audit")
    child.add_argument("--evidence", required=True, type=Path)
    child.add_argument("--source-commit", required=True)
    child.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "plan":
        result, _ = cohort.plan()
    elif args.command == "prepare":
        result = prepare(args.root, args.profile, args.source_commit)
    elif args.command == "collect":
        result = collect(args.root, args.profile, args.qualification)
    else:
        result = audit(args.evidence, args.source_commit, args.output)
    if result.get("reports"):
        result = {"status": result["status"], "sha256": result["sha256"], "reports": len(result["reports"]),
                  "configurations": sum(len(r["binding"]["profiles"]) for r in result["reports"]),
                  "publication_authorized": False}
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Run source tests and frozen plumbing fixtures with explicit archive exclusions.

This is not the private historical-evidence audit. Platform skips are reported;
a Linux-only collector skipped on another platform has not been validated there.
"""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
FORMAT = "crucible-source-test-scope-v1"


def read_scope(path):
    scope = json.loads(Path(path).read_text())
    if set(scope) != {"format", "exclude_modules", "exclude_tests"} or scope["format"] != FORMAT:
        raise ValueError("Unknown source-test scope format")
    for field in ("exclude_modules", "exclude_tests"):
        if not isinstance(scope[field], dict) or any(
                not isinstance(key, str) or not isinstance(reason, str) or not reason.strip()
                for key, reason in scope[field].items()):
            raise ValueError("Scope exclusions need explicit names and reasons")
    for name in scope["exclude_modules"]:
        if not name.startswith("tests/") or not name.endswith(".py") or ".." in Path(name).parts:
            raise ValueError("Archive module exclusion must name a test source inside tests/")
    return scope


class SourceLoader(unittest.TestLoader):
    def __init__(self, excluded_paths):
        super().__init__()
        self.excluded_paths = {Path(path).resolve() for path in excluded_paths}

    def _match_path(self, path, full_path, pattern):
        # unittest has no public filename-exclusion option. Filter its filename
        # match before import, so the omitted research module is never loaded.
        return (Path(full_path).resolve() not in self.excluded_paths
                and super()._match_path(path, full_path, pattern))


@contextmanager
def import_paths(root):
    original = sys.path[:]
    sys.path[:0] = [str(root), str(root / "tests"), str(root / "evaluation")]
    try:
        yield
    finally:
        sys.path[:] = original


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


def select_tests(suite, exclusions):
    tests = list(flatten(suite))
    identifiers = {test.id() for test in tests}
    stale = set(exclusions) - identifiers
    if stale:
        raise ValueError("Stale archive-test exclusions: " + ", ".join(sorted(stale)))
    selected = [test for test in tests if test.id() not in exclusions]
    if not selected:
        raise ValueError("Source scope selected no tests")
    return unittest.TestSuite(selected), [test.id() for test in selected], len(tests)


def discover_tests(root, scope):
    root = Path(root).resolve()
    loader = SourceLoader(root / name for name in scope["exclude_modules"])
    with import_paths(root):
        suite = loader.discover(str(root / "tests"), pattern="test_*.py", top_level_dir=str(root / "tests"))
        # Frozen runner fixtures have their own import root. This also discovers
        # future test_*.py modules added beside test_kit and test_protocol.
        suite.addTests(loader.discover(str(root / "evaluation"), pattern="test_*.py",
                                       top_level_dir=str(root / "evaluation")))
    if loader.errors:
        raise ValueError("Test discovery/import failed:\n" + "\n".join(loader.errors))
    return select_tests(suite, scope["exclude_tests"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verbose", action="store_true", help="Show every selected test")
    parser.add_argument("--json", type=Path, help="Write the exact selection, exclusions and result to this file")
    args = parser.parse_args()
    os.chdir(ROOT)
    try:
        scope = read_scope(ROOT / "tests/source-scope.json")
        with import_paths(ROOT):
            suite, selected, discovered = discover_tests(ROOT, scope)
            print(f"Source checks: {len(selected)} selected; {len(scope['exclude_tests'])} explicit archive tests excluded.", flush=True)
            for name, reason in sorted({**scope["exclude_modules"], **scope["exclude_tests"]}.items()):
                print(f"  Excluded {name}: {reason}", flush=True)
            started = time.monotonic()
            result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(suite)
    except (ValueError, ImportError) as error:
        parser.exit(2, str(error) + "\n")
    report = {"format": "crucible-source-check-result-v1", "scope": scope,
              "selected_test_ids": selected, "discovered_tests": discovered,
              "tests_run": result.testsRun, "elapsed_seconds": time.monotonic() - started,
              "failures": [test.id() for test, _ in result.failures],
              "errors": [test.id() for test, _ in result.errors],
              "skips": [{"id": test.id(), "reason": reason} for test, reason in result.skipped],
              "status": "passed" if result.wasSuccessful() else "failed",
              "boundary": "Source tests and generated plumbing fixtures only; no archived evidence audit, external dependency rebuild or official worker qualification."}
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    for test, reason in result.skipped:
        print(f"  Skipped {test.id()}: {reason}", flush=True)
    print(f"Source checks {report['status']}: {result.testsRun} tests, {len(result.skipped)} reported skips.", flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())

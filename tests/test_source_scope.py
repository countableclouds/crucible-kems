"""Source-test scope must fail closed without importing omitted archive tests."""
from pathlib import Path
import sys
import tempfile
import unittest

from scripts import check_source as check


class SourceScopeTests(unittest.TestCase):
    def tree(self, files):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "tests").mkdir()
        (root / "evaluation").mkdir()
        for name, raw in files.items():
            (root / name).write_text(raw)
            self.addCleanup(sys.modules.pop, Path(name).stem, None)
        return root

    @staticmethod
    def fixture(method="test_ok"):
        return f"import unittest\nclass Example(unittest.TestCase):\n    def {method}(self): pass\n"

    def test_new_source_and_frozen_fixture_modules_are_discovered(self):
        root = self.tree({"tests/test_scope_source_fixture.py": self.fixture(),
                          "evaluation/test_scope_frozen_fixture.py": self.fixture()})
        suite, selected, discovered = check.discover_tests(root, {"exclude_modules": {}, "exclude_tests": {}})
        self.assertEqual(discovered, 2)
        self.assertEqual(set(selected), {"test_scope_source_fixture.Example.test_ok",
                                         "test_scope_frozen_fixture.Example.test_ok"})
        self.assertEqual(suite.countTestCases(), 2)

    def test_explicit_module_is_excluded_before_import_and_may_be_undistributed(self):
        root = self.tree({"tests/test_scope_source_fixture.py": self.fixture(),
                          "tests/test_scope_archive_fixture.py": "raise RuntimeError('Archive module was imported')\n"})
        scope = {"exclude_modules": {"tests/test_scope_archive_fixture.py": "Private archive"}, "exclude_tests": {}}
        self.assertEqual(check.discover_tests(root, scope)[1], ["test_scope_source_fixture.Example.test_ok"])
        (root / "tests/test_scope_archive_fixture.py").unlink()
        self.assertEqual(check.discover_tests(root, scope)[1], ["test_scope_source_fixture.Example.test_ok"])

    def test_unknown_exclusion_and_test_import_failure_are_errors(self):
        root = self.tree({"tests/test_scope_source_fixture.py": self.fixture()})
        with self.assertRaisesRegex(ValueError, "Stale archive-test exclusions"):
            check.discover_tests(root, {"exclude_modules": {}, "exclude_tests": {"test_missing.Example.test_old": "Stale"}})
        (root / "tests/test_scope_import_failure.py").write_text("raise ImportError('missing required source')\n")
        self.addCleanup(sys.modules.pop, "test_scope_import_failure", None)
        with self.assertRaisesRegex(ValueError, "Test discovery/import failed"):
            check.discover_tests(root, {"exclude_modules": {}, "exclude_tests": {}})

    def test_only_the_exact_named_test_is_excluded(self):
        raw = self.fixture() + "    def test_archive(self): pass\n"
        root = self.tree({"tests/test_scope_source_fixture.py": raw})
        suite, selected, discovered = check.discover_tests(root, {
            "exclude_modules": {}, "exclude_tests": {"test_scope_source_fixture.Example.test_archive": "Saved receipt"}})
        self.assertEqual(discovered, 2)
        self.assertEqual(selected, ["test_scope_source_fixture.Example.test_ok"])
        self.assertEqual(suite.countTestCases(), 1)


if __name__ == "__main__":
    unittest.main()

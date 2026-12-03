from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from crucible_schemes import benchmark, catalogue as c, cli, workflow
from crucible_schemes.native_v3 import native
import test_workflow as fixtures


class DependencyPreflightTests(unittest.TestCase):
    def test_required_library_fails_before_benchmark_or_evaluation_creates_output(self):
        definition=c.construction("ml-kem","fips203-oqs016-v1")
        row=definition["configurations"][0]
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(native,"run_command",side_effect=AssertionError("Preflight compiled code")), \
                patch.object(native,"build",side_effect=AssertionError("Missing dependency reached build")):
            target=Path(directory)/"missing"
            with self.assertRaisesRegex(ValueError,"requires --dependency"):
                benchmark.run(definition,row,target)
            self.assertFalse(target.exists())
            with self.assertRaisesRegex(ValueError,"requires --dependency"):
                workflow.evaluate("ml-kem",target,release=definition["release"],
                                  configurations=[row["id"]],memory_mode="rss")
            self.assertFalse(target.exists())

    def test_only_explicit_native_self_contained_declarations_allow_no_artifact(self):
        for declaration in ("none","Self-contained test code"):
            self.assertEqual(benchmark.dependency_inputs(None,{},
                {"kind":"native","dependency":declaration}),([],[],[]))
        for backend in ({"kind":"oqs","dependency":"none"},
                        {"kind":"native","dependency":"Pinned NTRU Prime and OpenSSL"},
                        {"kind":"native","dependency":"This prose says no dependencies"},
                        {"kind":"native"}):
            with self.subTest(backend=backend), self.assertRaisesRegex(ValueError,"requires --dependency"):
                benchmark.dependency_inputs(None,{},backend)
        with self.assertRaisesRegex(ValueError,"configuration-bound"):
            benchmark.dependency_inputs(None,{},
                {"kind":"native","dependency":"none","compiled_parameters":["table"]})


class ToolPreflightTests(unittest.TestCase):
    def test_compiler_probe_is_bounded_and_does_not_compile(self):
        def version(command,directory,*,timeout):
            (directory/"tool-cache").write_text("temporary probe fixture")
            return b"Debian clang version fixture"
        with patch.object(benchmark.platform,"system",return_value="Linux"), \
                patch.object(benchmark.shutil,"which",return_value="/usr/bin/size"), \
                patch.object(native,"run_command",side_effect=version) as run:
            benchmark.preflight_tools()
        self.assertEqual(run.call_count,1)
        self.assertEqual(run.call_args.args[0],["cc","--version"])
        self.assertEqual(run.call_args.kwargs,{"timeout":10})
        self.assertNotEqual(run.call_args.args[1],Path.cwd())
        self.assertFalse(run.call_args.args[1].exists())

    def test_missing_or_wrong_compiler_has_actionable_error(self):
        with patch.object(benchmark.platform,"system",return_value="Linux"):
            with patch.object(native,"run_command",side_effect=FileNotFoundError):
                with self.assertRaisesRegex(ValueError,"Install/select Clang as cc"):
                    benchmark.preflight_tools()
            with patch.object(native,"run_command",return_value=b"gcc fixture"):
                with self.assertRaisesRegex(ValueError,"Clang selected as cc"):
                    benchmark.preflight_tools()

    def test_missing_footprint_tool_or_macos_sdk_is_reported_before_build(self):
        with patch.object(benchmark.platform,"system",return_value="Linux"), \
                patch.object(native,"run_command",return_value=b"clang fixture"), \
                patch.object(benchmark.shutil,"which",return_value=None):
            with self.assertRaisesRegex(ValueError,"size tool"):
                benchmark.preflight_tools()
        with patch.object(benchmark.platform,"system",return_value="Darwin"), \
                patch.object(benchmark.shutil,"which",return_value="/usr/bin/size"), \
                patch.object(native,"run_command",side_effect=[b"clang fixture",FileNotFoundError()]):
            with self.assertRaisesRegex(ValueError,"working macOS SDK"):
                benchmark.preflight_tools()


class EvaluationPreflightTests(unittest.TestCase):
    setUp=fixtures.WorkflowTests.setUp
    tearDown=fixtures.WorkflowTests.tearDown

    def test_missing_tool_leaves_no_evaluation_or_benchmark_directory(self):
        target=self.root/"missing-tool"
        with patch.object(benchmark,"preflight_tools",side_effect=ValueError("Missing compiler tool")), \
                patch.object(native,"build",side_effect=AssertionError("Tool error reached build")):
            with self.assertRaisesRegex(ValueError,"Missing compiler tool"):
                workflow.evaluate("workflow-fixture",target,memory_mode="rss")
            self.assertFalse(target.exists())
            with self.assertRaisesRegex(ValueError,"Missing compiler tool"):
                benchmark.run(self.definition,self.definition["configurations"][0],target)
            self.assertFalse(target.exists())


class InspectionCliTests(unittest.TestCase):
    def invoke(self,*arguments):
        stdout,stderr=io.StringIO(),io.StringIO()
        with patch("sys.argv",["crucible-schemes",*arguments]),redirect_stdout(stdout),redirect_stderr(stderr):
            try:
                cli.main()
            except SystemExit as error:
                self.assertEqual(error.code,0)
        return stdout.getvalue()

    def test_show_distinguishes_research_default_from_explicit_published_release(self):
        with patch.object(native,"run_command",side_effect=AssertionError("Inspection executed a tool")):
            default=json.loads(self.invoke("show","ml-kem"))
            published=json.loads(self.invoke("show","ml-kem","--release","fips203-oqs016-v1"))
        self.assertEqual(default["selected_release"],"compressed-research-v4")
        self.assertEqual(default["release_selection"],"default-research")
        self.assertEqual(published["selected_release_kind"],"published-reference")
        self.assertEqual(published["release_selection"],"explicit")
        self.assertEqual(published["default_implementation"],"reference-v1")
        self.assertEqual(published["first_configuration"]["alias"],"ml-kem-fips203-oqs016-v1-ml-kem-512")
        self.assertTrue((c.ROOT/published["specification"]).is_file())
        self.assertTrue((c.ROOT/published["implementations"][0]["adapter"]).is_file())

    def test_local_evaluation_help_explains_expensive_defaults_and_result(self):
        help_text=" ".join(self.invoke("evaluate","--help").split())
        for detail in ("FULL declared route","custom research variant","auto adds available",
                       "dashboard.html","existing output is never overwritten"):
            self.assertIn(detail,help_text)


if __name__=="__main__":unittest.main()

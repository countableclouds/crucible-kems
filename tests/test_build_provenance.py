import contextlib
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from crucible_schemes import build_provenance as provenance
from crucible_schemes import catalogue
from scripts import build_liboqs


def generated_build(build, source):
    compiler_dir = build / "CMakeFiles/3.31.0"
    compiler_dir.mkdir(parents=True)
    (compiler_dir / "CMakeCCompiler.cmake").write_text(
        'set(CMAKE_C_COMPILER "/opt/pinned/clang-19")\n'
        'set(CMAKE_C_COMPILER_ID "Clang")\n'
        'set(CMAKE_C_COMPILER_VERSION "19.1.7")\n'
        'set(CMAKE_C_COMPILER_TARGET "aarch64-linux-gnu")\n')
    (compiler_dir / "CMakeASMCompiler.cmake").write_text(
        'set(CMAKE_ASM_COMPILER "/opt/pinned/clang-19")\n'
        'set(CMAKE_ASM_COMPILER_ID "Clang")\n'
        'set(CMAKE_ASM_COMPILER_VERSION "")\n')
    (build / "CMakeCache.txt").write_text(
        'CMAKE_C_COMPILER:FILEPATH=/opt/pinned/clang-19\n'
        'CMAKE_C_FLAGS_RELEASE:STRING=-O3 -DNDEBUG\n'
        'CMAKE_BUILD_TYPE:STRING=Release\n'
        'OQS_OPT_TARGET:STRING=generic\n'
        'OQS_DIST_BUILD:BOOL=OFF\n'
        'OQS_USE_OPENSSL:BOOL=OFF\n'
        'OQS_USE_ARM_NEON_INSTRUCTIONS:BOOL=ON\n'
        'OQS_UNRELATED_CREDENTIAL:STRING=must-not-be-retained\n'
        'UNRELATED_CREDENTIAL:STRING=must-not-be-retained\n')
    include = build / "include/oqs"
    include.mkdir(parents=True)
    (include / "oqsconfig.h").write_text(
        '#define OQS_ENABLE_KEM_ml_kem_512 1\n'
        '#define OQS_ENABLE_KEM_ml_kem_512_aarch64 1\n'
        '#define OQS_USE_ARM_NEON_INSTRUCTIONS 1\n'
        '/* #undef OQS_USE_OPENSSL */\n')
    commands = [{"directory": str(build), "file": str(source / "src/kem/ml_kem/core.c"),
                 "command": '/opt/pinned/clang-19 -O3 -march=armv8-a+crypto -c core.c'},
                {"directory": str(build), "file": str(source / "src/kem/ml_kem/ntt.S"),
                 "arguments": ["/opt/pinned/clang-19", "-c", "ntt.S"]},
                {"directory": str(build), "file": str(source / "tests/test_kem.c"),
                 "command": "/opt/pinned/clang-19 -c test_kem.c"}]
    (build / "compile_commands.json").write_text(json.dumps(commands))


class BuildProvenanceTests(unittest.TestCase):
    def test_final_formatted_artifact_fits_dependency_reader_at_exact_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            framing = len((json.dumps({"metadata": ""}, indent=2, sort_keys=True) + "\n").encode("utf-8"))
            record = {"metadata": "x" * (16_000_000 - framing)}
            accepted = root / "accepted.json"
            build_liboqs.write_artifact(accepted, record)
            self.assertEqual(accepted.stat().st_size, 16_000_000)
            self.assertEqual(catalogue.read(accepted), record)
            record["metadata"] += "x"
            rejected = root / "rejected.json"
            with self.assertRaisesRegex(ValueError, "16,000,001 bytes.*at most 16,000,000"):
                build_liboqs.write_artifact(rejected, record)
            self.assertFalse(rejected.exists())

    def test_builder_retains_effective_generic_arm_backend_and_cmake_compiler(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_source = root / ("liboqs-" + build_liboqs.COMMIT)
            archive_source.mkdir()
            (archive_source / "source.c").write_text("/* Source inventory fixture. */\n")
            archive = root / "source.tar"
            with tarfile.open(archive, "w") as handle:
                handle.add(archive_source, arcname=archive_source.name)
            output = root / "dependency"

            def build_step(command, **kwargs):
                if "-S" in command:
                    generated_build(output / "build", output / "source" / archive_source.name)
                else:
                    library = output / "build/lib/liboqs.a"
                    library.parent.mkdir()
                    library.write_bytes(b"Non-executable archive fixture")

            with patch.object(build_liboqs, "ARCHIVE", hashlib.sha256(archive.read_bytes()).hexdigest()), \
                    patch("sys.argv", ["build_liboqs.py", "--archive", str(archive), "--output", str(output)]), \
                    patch.object(build_liboqs.subprocess, "run", side_effect=build_step) as run, \
                    patch.object(build_liboqs.subprocess, "check_output", return_value="cmake fixture") as version, \
                    patch.object(build_liboqs.platform, "platform", return_value="Linux fixture"), \
                    contextlib.redirect_stdout(io.StringIO()):
                build_liboqs.main()

            artifact = json.loads((output / "artifact.json").read_text())
            self.assertEqual(artifact["compiler"], "Clang 19.1.7 (/opt/pinned/clang-19)")
            # The shell's cc is never queried as a substitute for CMake's compiler.
            version.assert_called_once_with(["cmake", "--version"], text=True)
            self.assertIn("-DCMAKE_EXPORT_COMPILE_COMMANDS=ON", run.call_args_list[0].args[0])
            config = artifact["build_provenance"]
            self.assertEqual(config["cache"]["OQS_OPT_TARGET"], "generic")
            self.assertEqual(config["cache"]["CMAKE_C_FLAGS_RELEASE"], "-O3 -DNDEBUG")
            self.assertEqual(config["oqsconfig"]["OQS_ENABLE_KEM_ml_kem_512_aarch64"], "1")
            self.assertIsNone(config["oqsconfig"]["OQS_USE_OPENSSL"])
            self.assertEqual(len(config["translation_units"]), 2)
            self.assertIn("-march=armv8-a+crypto", config["translation_units"][0]["command"])
            self.assertEqual(config["compilers"]["C"]["compiler_target"], "aarch64-linux-gnu")
            self.assertEqual(config["compilers"]["ASM"]["compiler_version"], "")
            self.assertNotIn("must-not-be-retained", json.dumps(artifact))
            self.assertEqual(len(artifact["provenance_collector_sha256"]), 64)

    def test_missing_or_ambiguous_generated_configuration_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); build = root / "build"; source = root / "source"
            generated_build(build, source)
            header = build / "include/oqs/oqsconfig.h"
            header.unlink()
            with self.assertRaises(FileNotFoundError):
                provenance.collect_liboqs(build, source)
            second = build / "CMakeFiles/3.32.0"
            second.mkdir()
            (second / "CMakeCCompiler.cmake").write_text("ambiguous compiler")
            with self.assertRaisesRegex(ValueError, "one generated CMake compiler"):
                provenance.collect_liboqs(build, source)

    def test_oversized_or_empty_library_commands_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); build = root / "build"; source = root / "source"
            generated_build(build, source)
            with patch.object(provenance, "MAX_COMMAND_BYTES", 10):
                with self.assertRaisesRegex(ValueError, "size limit"):
                    provenance.collect_liboqs(build, source)
            database = build / "compile_commands.json"
            database.write_text(json.dumps([{"directory": str(build), "file": str(source / "tests/check.c"),
                                             "command": "cc -c check.c"}]))
            with self.assertRaisesRegex(ValueError, "no liboqs library translation units"):
                provenance.collect_liboqs(build, source)


if __name__ == "__main__":
    unittest.main()

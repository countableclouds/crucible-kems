import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import check_code_endpoints as check


class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.base = self.root / "oqs"
        self.derived = self.root / "derived"
        self.source = self.base / "source" / ("liboqs-" + check.COMMIT)
        self.config = check.c.select(check.c.construction("hqc", check.FAMILIES["hqc"][0]),
                                     configuration=check.FAMILIES["hqc"][3])
        self.parts = [bytes([i + 1]) * self.config["sizes"][name] for i, name in enumerate(check.FIELDS)]
        self.transcript = b"".join(self.parts)
        self.kat = b"count = 0\n" + b"".join(name.encode() + b" = " + value.hex().encode() + b"\n"
                                             for name, value in zip(("pk", "sk", "ct", "ss"), self.parts))
        self.kat_sha = hashlib.sha256(self.kat).hexdigest()
        self.library = self.write(self.base / "build/lib/liboqs.a", b"base library fixture")
        self.header = self.write(self.base / "build/include/oqs/oqs.h", b"generated header fixture")
        self.kat_binary = self.write(self.base / "build/tests/kat_kem", b"baseline executable fixture")
        sources = [self.write(self.source / name, b"pinned test source fixture") for name in
                   ("src/common/rand/rand_nist.c", "tests/test_helpers.c", "tests/test_helpers.h")]
        table = self.write(self.source / "tests/KATs/kem/kats.json",
                           json.dumps({"HQC-1": {"single": self.kat_sha}}).encode())
        self.patch_table = patch.object(check, "KAT_TABLE", check.sha(table))
        self.patch_table.start(); self.addCleanup(self.patch_table.stop)
        core = self.write(self.derived / "source/construction.h", b"derived header fixture")
        self.derived_library = self.write(self.derived / "libconstruction.a", b"derived library fixture")
        common = {"source_commit": check.COMMIT, "source_archive_sha256": check.ARCHIVE}
        base_record = {**common, "library": str(self.library), "library_sha256": check.sha(self.library),
                       "include": str(self.header.parents[1]),
                       "sources": [{"path": str(p.relative_to(self.source)), "sha256": check.sha(p)} for p in sources]}
        derived_record = {**common, "format": "crucible-parameterized-native-build-v1",
                          "scheme": "hqc", "release": check.FAMILIES["hqc"][0], "configuration": self.config["id"],
                          "parameters": self.config["parameters"], "builder_sha256": check.BUILDER,
                          "library": str(self.derived_library), "library_sha256": check.sha(self.derived_library),
                          "base_library_sha256": check.sha(self.library),
                          "libraries": [str(self.derived_library), str(self.library)],
                          "include": str(core.parent),
                          "includes": [str(core.parent), base_record["include"], str(self.source / "src/common/pqclean_shims")],
                          "source_files": [{"path": core.name, "sha256": check.sha(core)}],
                          "commands": [["do-not-execute-metadata"]]}
        self.base_artifact = self.write(self.base / "artifact.json", json.dumps(base_record).encode())
        self.artifact = self.write(self.derived / "artifact.json", json.dumps(derived_record).encode())

    @staticmethod
    def write(path, raw):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return path

    def run_fixture(self, command, **kwargs):
        if command[0] == "cc":
            Path(command[-1]).write_bytes(b"checker executable fixture")
            result = b""
        elif command[0] == str(self.kat_binary):
            result = self.kat
        else:
            result = self.transcript
        return subprocess.CompletedProcess(command, 0, stdout=result)

    def invoke(self):
        return check.check_endpoint("hqc", self.artifact, self.base_artifact, self.root / "output")

    def test_full_transcript_uses_isolated_processes_and_fixed_compile_command(self):
        with patch.object(check.subprocess, "run", side_effect=self.run_fixture) as run:
            record = self.invoke()
        self.assertEqual(record["compared_bytes"], len(self.transcript))
        self.assertEqual(record["dependency_sha256"], check.sha(self.artifact))
        self.assertEqual(record["derived_library_sha256"], check.sha(self.derived_library))
        self.assertEqual(record["base_library_sha256"], check.sha(self.library))
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual(len(commands), 3)
        self.assertEqual(commands[1], [str(self.kat_binary), "HQC-1"])
        self.assertEqual(commands[2], [str(self.root / "output/adapter-kat"), "HQC-1"])
        self.assertIn(str(self.source / "tests/test_helpers.c"), commands[0])
        self.assertNotIn("do-not-execute-metadata", json.dumps(commands))
        self.assertTrue(all("shell" not in call.kwargs for call in run.call_args_list))

    def test_derived_byte_disagreement_fails(self):
        self.transcript = self.transcript[:-1] + b"\xff"
        with patch.object(check.subprocess, "run", side_effect=self.run_fixture), \
                self.assertRaisesRegex(ValueError, "Derived adapter differs"):
            self.invoke()

    def test_baseline_must_match_pinned_kat(self):
        self.kat += b"unexpected output\n"
        with patch.object(check.subprocess, "run", side_effect=self.run_fixture), \
                self.assertRaisesRegex(ValueError, "pinned known answer"):
            self.invoke()

    def test_changed_library_fails_before_execution(self):
        self.library.write_bytes(b"changed")
        with patch.object(check.subprocess, "run") as run, \
                self.assertRaisesRegex(ValueError, "library changed"):
            self.invoke()
        run.assert_not_called()

    def test_wrong_configuration_fails_before_execution(self):
        record = json.loads(self.artifact.read_text()); record["configuration"] = "0" * 64
        self.artifact.write_text(json.dumps(record))
        with patch.object(check.subprocess, "run") as run, \
                self.assertRaisesRegex(ValueError, "Wrong endpoint dependency"):
            self.invoke()
        run.assert_not_called()

    def test_header_changed_during_execution_fails(self):
        def changed(command, **kwargs):
            result = self.run_fixture(command, **kwargs)
            if command[0] == str(self.kat_binary): self.header.write_bytes(b"changed")
            return result
        with patch.object(check.subprocess, "run", side_effect=changed), \
                self.assertRaisesRegex(ValueError, "Headers changed"):
            self.invoke()

    def test_kat_lengths_and_duplicate_fields_are_rejected(self):
        for malformed in (self.kat.replace(b"pk = ", b"pk = 00"), self.kat + b"ss = 00\n"):
            with self.subTest(malformed=len(malformed)), self.assertRaises(ValueError):
                check.parse_kat(malformed, hashlib.sha256(malformed).hexdigest(), self.config["sizes"])
        self.assertEqual(check.parse_kat(self.kat.replace(b"\n", b"\r\n"), self.kat_sha,
                                         self.config["sizes"]), self.transcript)


class SourceAuditTests(unittest.TestCase):
    def test_duplicate_or_escaping_inventory_is_rejected(self):
        row = {"path": "a.c", "sha256": "0" * 64}
        for rows in ([row, row], [{**row, "path": "../a.c"}], [{**row, "path": "/a.c"}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError): check.inventory(rows)

    def test_mceliece_general_sampler_rule_and_sizes_at_transitions(self):
        configs = check.c.construction("classic-mceliece", "length-research-v1")["configurations"]
        original = {"params.h": b"#define SYS_N 3488\n",
                    "api.h": b"#define PQCLEAN_MCELIECE348864_CLEAN_CRYPTO_PUBLICKEYBYTES 261120\n"
                             b"#define PQCLEAN_MCELIECE348864_CLEAN_CRYPTO_SECRETKEYBYTES 6492\n",
                    "encrypt.c": b"SYS_T * 2\n" * 4}
        for n, tau in ((840, 512), (992, 512), (1024, 256), (2000, 256), (2056, 128), (3488, 128)):
            config = next(row for row in configs if row["parameters"]["n"] == n)
            with self.subTest(n=n):
                files = check.specialized_sources("classic-mceliece", config, original, {})
                self.assertEqual(files["encrypt.c"], hashlib.sha256((str(tau) + "\n").encode() * 4).hexdigest())
                wrong = copy.deepcopy(config); wrong["parameters"]["fixed_weight_sampling_batch"] *= 2
                with self.assertRaisesRegex(ValueError, "parameter relation"):
                    check.specialized_sources("classic-mceliece", wrong, original, {})


if __name__ == "__main__":
    unittest.main()

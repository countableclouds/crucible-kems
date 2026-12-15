"""Fail-closed run-scoped dependency transfers, with no native fixture build."""
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from crucible_schemes import catalogue as c, shared_dependencies as shared, workflow

spec = importlib.util.spec_from_file_location("prepare_shared", c.ROOT / "scripts/prepare_shared_dependencies.py")
prepare = importlib.util.module_from_spec(spec);spec.loader.exec_module(prepare)
spec = importlib.util.spec_from_file_location("evaluate_shared", c.ROOT / "scripts/evaluate_on_ci.py")
evaluate = importlib.util.module_from_spec(spec);spec.loader.exec_module(evaluate)


class SharedDependencyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name);self.destination = self.base / "run/1"
        self.root = self.destination / "oqs";self.root.mkdir(parents=True)
        self.source = {"repository": "fixtures/public-project", "repository_id": "987654321", "commit": "a" * 40,
                       "run_id": "123", "run_attempt": "1", "producer_sha256": "b" * 64}
        self.abi = {"compiler": "exact tool digest", "target": "x86_64-linux", "headers": "exact headers"}
        for path, data in {"build/lib/liboqs.a": b"library", "build/include/oqs/header.h": b"header",
                           "build/CMakeCache.txt": b"OQS_OPT_TARGET:STRING=generic\nOQS_DIST_BUILD:BOOL=OFF\n",
                           "build/tests/kat_kem": b"executable", "source/pinned.c": b"source"}.items():
            file = self.root / path;file.parent.mkdir(parents=True, exist_ok=True);file.write_bytes(data)
        (self.root / "build/tests/kat_kem").chmod(0o755)
        (self.root / "build/include/alias.h").symlink_to("oqs/header.h")
        recipe = shared.RECIPES["liboqs"]
        record = {"format": "crucible-dependency-build-v1", "source_archive_sha256": recipe["archive_sha256"], "source_url": recipe["url"],
                  "builder_sha256": workflow.sha(c.ROOT / "scripts" / recipe["builder"]),
                  "library": str(self.root / "build/lib/liboqs.a"),
                  "library_sha256": workflow.sha(self.root / "build/lib/liboqs.a"),
                  "include": str(self.root / "build/include")}
        workflow.write(self.root / "artifact.json", record)
        self.archive = self.base / "liboqs.tar.gz"
        self.digest = shared.pack(self.root, self.archive, "liboqs", self.source, self.abi, {"phases": []})
        shutil.rmtree(self.root)

    def restore(self, **changes):
        args = dict(archive_path=self.archive, expected_sha256=self.digest, name="liboqs", source=self.source, abi=self.abi, base=self.destination)
        args.update(changes)
        return shared.restore(**args)

    def rewrite(self, edit):
        with tarfile.open(self.archive) as archive:
            items = [(item, archive.extractfile(item).read() if item.isfile() else None) for item in archive]
        edit(items)
        self.archive.unlink()
        with tarfile.open(self.archive, "w:gz") as archive:
            for item, raw in items:
                if raw is not None:item.size = len(raw)
                archive.addfile(item, io.BytesIO(raw) if raw is not None else None)

    def test_two_independent_consumers_restore_identical_paths_and_bytes(self):
        for _ in range(2):
            root, manifest = self.restore()
            self.assertEqual(shared.inventory(root), manifest["inventory"])
            self.assertTrue(os.access(root / "build/tests/kat_kem", os.X_OK))
            self.assertEqual((root / "build/include/alias.h").read_bytes(), b"header")
            self.assertEqual(json.loads((root / "artifact.json").read_text())["library"], str(root / "build/lib/liboqs.a"))
            shutil.rmtree(root)

    def test_archive_and_manifest_cannot_self_certify(self):
        def edit(items):
            info, raw = items[0];manifest = json.loads(raw);manifest["build_host"]["platform"] = "forged"
            items[0] = info, json.dumps(manifest).encode()
        self.rewrite(edit)
        with self.assertRaisesRegex(ValueError, "preparation job digest"):self.restore()
        self.assertFalse(self.root.exists())

    def test_tampered_library_header_binary_and_record_rejected(self):
        original = self.archive.read_bytes()
        for name in ("build/lib/liboqs.a", "build/include/oqs/header.h", "build/tests/kat_kem", "artifact.json", "source/pinned.c"):
            with self.subTest(name=name):
                self.archive.write_bytes(original)
                def edit(items):
                    for i, (info, raw) in enumerate(items):
                        if info.name == "tree/" + name:items[i] = info, bytes([raw[0] ^ 1]) + raw[1:]
                self.rewrite(edit)
                # Even with this modified archive's digest, altered bytes are
                # rejected before extraction or a compatibility rebuild.
                for abi in (self.abi, {**self.abi, "headers": "different"}):
                    with self.assertRaisesRegex(ValueError, "inventory differs") as caught:
                        self.restore(expected_sha256=workflow.sha(self.archive), abi=abi)
                    self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
                self.assertFalse(self.root.exists())

    def test_wrong_source_run_attempt_and_producer_rejected_before_extraction(self):
        for field in ("repository", "repository_id", "commit", "run_id", "run_attempt", "producer_sha256"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "source/run/recipe"):
                self.restore(source={**self.source, field: "wrong"}, abi={**self.abi, "headers": "different"})
        self.assertFalse(self.root.exists())

    def test_intact_abi_mismatch_is_distinct_and_never_extracted(self):
        for field in self.abi:
            with self.subTest(field=field), self.assertRaises(shared.IncompatibleDependency) as caught:
                self.restore(abi={**self.abi, field: "wrong"})
            self.assertEqual(caught.exception.differing_fields, [field])
            self.assertEqual(caught.exception.prepared, self.abi)
            self.assertFalse(self.root.exists())
        with self.assertRaisesRegex(ValueError, "absolute path"):
            self.restore(base=self.base / "relocated")

    def test_integrity_and_identity_failures_take_precedence_over_abi_mismatch(self):
        wrong_abi = {**self.abi, "headers": "different runner"}
        for changes in ({"source": {**self.source, "run_attempt": "2"}},
                        {"expected_sha256": "0" * 64}, {"base": self.base / "wrong-root"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError) as caught:
                self.restore(abi=wrong_abi, **changes)
            self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
        def corrupt(items):
            for i, (info, raw) in enumerate(items):
                if info.name == "tree/build/lib/liboqs.a":items[i] = info, b"changed"
        self.rewrite(corrupt)
        with self.assertRaises(ValueError) as caught:
            self.restore(abi=wrong_abi, expected_sha256=workflow.sha(self.archive))
        self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
        self.assertFalse(self.root.exists())

    def test_inconsistent_receipt_is_fatal_even_with_a_different_abi(self):
        original = self.archive.read_bytes()
        for field, value in (("source_archive_sha256", "0" * 64), ("builder_sha256", "0" * 64),
                             ("library_sha256", "0" * 64), ("library", "/elsewhere/lib.a"),
                             ("include", "/elsewhere/include")):
            with self.subTest(field=field):
                self.archive.write_bytes(original)
                def edit(items):
                    manifest = json.loads(items[0][1])
                    for i, (info, raw) in enumerate(items):
                        if info.name != "tree/artifact.json":continue
                        record = json.loads(raw);record[field] = value
                        raw = json.dumps(record).encode();items[i] = info, raw
                        import hashlib
                        digest = hashlib.sha256(raw).hexdigest()
                        manifest["artifact_sha256"] = digest
                        row = next(r for r in manifest["inventory"] if r["path"] == "artifact.json")
                        row.update(sha256=digest, size=len(raw))
                    items[0] = items[0][0], json.dumps(manifest).encode()
                self.rewrite(edit)
                with self.assertRaises(ValueError) as caught:
                    self.restore(abi={**self.abi, "target": "different runner"}, expected_sha256=workflow.sha(self.archive))
                self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
                self.assertFalse(self.root.exists())

    def test_inconsistent_manifest_pins_cannot_be_rebuilt(self):
        original = self.archive.read_bytes()
        for field, value in (("artifact_sha256", "0" * 64), ("library_sha256", "0" * 64),
                             ("compatibility", {}), ("recipe", {})):
            self.archive.write_bytes(original)
            def edit(items):
                info, raw = items[0];manifest = json.loads(raw);manifest[field] = value
                items[0] = info, json.dumps(manifest).encode()
            self.rewrite(edit)
            with self.subTest(field=field), self.assertRaises(ValueError) as caught:
                self.restore(abi={**self.abi, "target": "different"}, expected_sha256=workflow.sha(self.archive))
            self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
            self.assertFalse(self.root.exists())

    def test_large_source_inventory_receipts_remain_supported(self):
        def edit(items):
            import hashlib
            manifest = json.loads(items[0][1])
            for i, (info, raw) in enumerate(items):
                if info.name != "tree/artifact.json":continue
                record = json.loads(raw);record["source_inventory_fixture"] = "x" * (1024**2 + 1)
                raw = json.dumps(record).encode();items[i] = info, raw
                digest = hashlib.sha256(raw).hexdigest();manifest["artifact_sha256"] = digest
                row = next(r for r in manifest["inventory"] if r["path"] == "artifact.json")
                row.update(sha256=digest, size=len(raw))
            items[0] = items[0][0], json.dumps(manifest).encode()
        self.rewrite(edit)
        digest = workflow.sha(self.archive)
        with self.assertRaises(shared.IncompatibleDependency):
            self.restore(expected_sha256=digest, abi={**self.abi,"headers":"different"})
        self.assertFalse(self.root.exists())
        root, _ = self.restore(expected_sha256=digest)
        self.assertGreater((root / "artifact.json").stat().st_size, 1024**2)

    def test_missing_archive_and_missing_digest_fail(self):
        with self.assertRaises(FileNotFoundError):self.restore(archive_path=self.base / "absent")
        with self.assertRaises(ValueError):self.restore(expected_sha256=None)

    def test_existing_destination_is_never_overwritten(self):
        self.root.mkdir()
        (self.root / "precious").write_text("keep")
        with self.assertRaisesRegex(ValueError, "must be new"):self.restore()
        self.assertEqual((self.root / "precious").read_text(), "keep")

    def test_duplicate_archive_member_or_unexpected_file_rejected(self):
        original = self.archive.read_bytes()
        for duplicate in (True, False):
            self.archive.write_bytes(original)
            def edit(items):
                if duplicate:items.append(copy.copy(items[0]))
                else:
                    info = tarfile.TarInfo("tree/extra");items.append((info, b"unexpected"))
            self.rewrite(edit)
            with self.assertRaises(ValueError) as caught:
                self.restore(expected_sha256=workflow.sha(self.archive), abi={**self.abi, "headers": "different"})
            self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
            self.assertFalse(self.root.exists())

    def test_duplicate_manifest_path_rejected(self):
        def edit(items):
            info, raw = items[0];manifest = json.loads(raw);manifest["inventory"].append(manifest["inventory"][0])
            items[0] = info, json.dumps(manifest).encode()
        self.rewrite(edit)
        with self.assertRaisesRegex(ValueError, "manifest and archive disagree"):
            self.restore(expected_sha256=workflow.sha(self.archive))

    def test_canonical_path_aliases_cannot_trigger_a_rebuild(self):
        original = self.archive.read_bytes()
        for alias in ("build//lib/liboqs.a", "build/./lib/liboqs.a"):
            self.archive.write_bytes(original)
            def edit(items):
                info, raw = items[0];manifest = json.loads(raw)
                source_row = next(row for row in manifest["inventory"] if row["path"] == "build/lib/liboqs.a")
                manifest["inventory"].append({**source_row,"path":alias})
                original_info, data = next((member, data) for member, data in items if member.name == "tree/build/lib/liboqs.a")
                member = copy.copy(original_info);member.name = "tree/" + alias
                items.append((member,data));items[0] = info,json.dumps(manifest).encode()
            self.rewrite(edit)
            with self.subTest(alias=alias), self.assertRaisesRegex(ValueError, "Noncanonical") as caught:
                self.restore(expected_sha256=workflow.sha(self.archive), abi={**self.abi,"headers":"different"})
            self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
            self.assertFalse(self.root.exists())

    def test_link_chains_are_rejected_before_compatibility_fallback(self):
        original = self.archive.read_bytes()
        for targets in ((".", "d/../escape"), ("s", "d")):
            self.archive.write_bytes(original)
            def edit(items):
                info, raw = items[0];manifest = json.loads(raw)
                for path, target in zip(("d","s"), targets):
                    member = tarfile.TarInfo("tree/"+path);member.type=tarfile.SYMTYPE
                    member.linkname=target;member.mode=0o777;items.append((member,None))
                    manifest["inventory"].append({"path":path,"kind":"symlink","target":target,"mode":member.mode})
                items[0] = info,json.dumps(manifest).encode()
            self.rewrite(edit)
            with self.assertRaisesRegex(ValueError, "Chained") as caught:
                self.restore(expected_sha256=workflow.sha(self.archive), abi={**self.abi,"headers":"different"})
            self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
            self.assertFalse(self.root.exists())

    def test_archived_receipts_use_strict_json_before_compatibility(self):
        original = self.archive.read_bytes()
        for prefix in (b'{"repeated":0,"repeated":1,', b'{"nonfinite":NaN,'):
            self.archive.write_bytes(original)
            def edit(items):
                import hashlib
                manifest = json.loads(items[0][1])
                for i, (info, raw) in enumerate(items):
                    if info.name != "tree/artifact.json":continue
                    raw=prefix+raw[1:];items[i]=info,raw;digest=hashlib.sha256(raw).hexdigest()
                    manifest["artifact_sha256"]=digest
                    next(row for row in manifest["inventory"] if row["path"]=="artifact.json").update(sha256=digest,size=len(raw))
                items[0]=items[0][0],json.dumps(manifest).encode()
            self.rewrite(edit)
            with self.assertRaises(ValueError) as caught:
                self.restore(expected_sha256=workflow.sha(self.archive), abi={**self.abi,"headers":"different"})
            self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
            self.assertFalse(self.root.exists())

    def test_traversal_absolute_link_and_hardlink_rejected(self):
        original = self.archive.read_bytes()
        for attack in ("traversal", "absolute", "hardlink"):
            self.archive.write_bytes(original)
            def edit(items):
                info, raw = items[0];manifest = json.loads(raw)
                member = tarfile.TarInfo("tree/../../escaped" if attack == "traversal" else "tree/evil")
                if attack == "traversal":member.size = 1;row = {"kind": "file", "size": 1, "sha256": "a" * 64}
                else:
                    member.type = tarfile.SYMTYPE if attack == "absolute" else tarfile.LNKTYPE
                    member.linkname = "/tmp/escaped";row = {"kind": "symlink", "target": member.linkname}
                manifest["inventory"].append({"path": member.name[5:], "mode": member.mode, **row})
                items[0] = info, json.dumps(manifest).encode();items.append((member, b"x" if attack == "traversal" else None))
            self.rewrite(edit)
            with self.assertRaises(ValueError) as caught:
                self.restore(expected_sha256=workflow.sha(self.archive), abi={**self.abi, "headers": "different"})
            self.assertNotIsInstance(caught.exception, shared.IncompatibleDependency)
            self.assertFalse(self.root.exists())

    def test_recipe_or_builder_change_rejected(self):
        with patch.object(shared, "RECIPES", {**shared.RECIPES, "liboqs": {**shared.RECIPES["liboqs"], "archive_sha256": "c" * 64}}):
            with self.assertRaises(ValueError):self.restore()

    def test_host_specific_target_and_compiler_overrides_rejected(self):
        root, _ = self.restore()
        (root / "build/CMakeCache.txt").write_text('OQS_OPT_TARGET:STRING=auto\nOQS_DIST_BUILD:BOOL=OFF\n')
        with self.assertRaisesRegex(ValueError, "generic CPU"):
            shared.validate_record(root, "liboqs")
        with patch.object(shared.platform, "system", return_value="Linux"),\
                patch.object(shared.platform, "machine", return_value="x86_64"),\
                patch.dict(os.environ, {"CFLAGS": "-march=native"}):
            with self.assertRaisesRegex(ValueError, "environment overrides"):shared.compatibility()

    def test_failed_preparation_has_no_success_output_and_retains_failure(self):
        output = self.base / "preparation";github_output = self.base / "github-output"
        with patch.object(sys, "argv", ["prepare", "--matrix", '{"include":[]}', "--output", str(output)]),\
                patch.object(prepare.shared, "identity", side_effect=ValueError("bad source")),\
                patch.dict(os.environ, {"GITHUB_OUTPUT": str(github_output)}):
            with self.assertRaises(ValueError):prepare.main()
        self.assertEqual(json.loads((output / "preparation-status.json").read_text())["status"], "failed")
        self.assertEqual(json.loads((output / "preparation-timings.json").read_text())["phases"][0]["status"], "failed")
        self.assertFalse(github_output.exists())

    def test_library_requirement_follows_selected_backend(self):
        self.assertEqual(shared.required("sntrup", "native"), "openssl")
        self.assertEqual(shared.required("rsa-kem", "native"), "openssl")
        self.assertEqual(shared.required("hqc", "native"), "openssl")
        self.assertEqual(shared.required("hqc", "code-research"), "liboqs")
        self.assertEqual(shared.required("sntrup", "oqs"), "liboqs")
        self.assertIsNone(shared.required("self-contained", "native"))

    def test_rsa_v5_is_an_openssl_consumer_in_the_real_scheduler_selection(self):
        rows = [{"scheme": "rsa-kem", "release": "5"},
                {"scheme": "ml-kem", "release": "compressed-research-v4"}]
        selected = shared.selections(rows)
        self.assertEqual([row["shared_dependency"] for row in selected], ["openssl", "openssl"])
        self.assertEqual(prepare.required({"include": selected}), ["openssl"])

    def test_sharing_counts_consumers_per_dependency_not_total_jobs(self):
        single = {"scheme": "dhkem-x25519", "release": "1", "configurations": "keep exact choice"}
        oqs = {"scheme": "sntrup", "release": "1"}
        native = {"scheme": "sntrup", "release": "3"}
        self.assertEqual(shared.selections([single])[0]["shared_dependency"], "")
        self.assertEqual([row["shared_dependency"] for row in shared.selections([single, oqs])], ["", ""])
        mixed = shared.selections([single, oqs, native])
        self.assertEqual([row["shared_dependency"] for row in mixed], ["openssl", "", "openssl"])
        self.assertEqual(mixed[0]["configurations"], single["configurations"])
        self.assertNotIn("shared_dependency", single)
        self.assertEqual(prepare.required({"include": mixed}), ["openssl"])
        forged = [{**oqs, "shared_dependency": "liboqs"}]
        self.assertEqual(prepare.required({"include": forged}), [])

    def test_requested_shared_failure_never_falls_back_to_local_build(self):
        consumer = self.base / "failed-consumer"
        with patch.object(evaluate, "ROOT", consumer),\
                patch.object(evaluate.shared_dependencies, "identity", return_value=self.source),\
                patch.object(evaluate.shared_dependencies, "compatibility", return_value=self.abi),\
                patch.object(evaluate.shared_dependencies, "destination", return_value=self.destination),\
                patch.object(evaluate.shared_dependencies, "restore", side_effect=ValueError("wrong attempt")),\
                patch.object(evaluate.subprocess, "run") as run,\
                patch.object(evaluate.workflow, "evaluate") as collect,\
                patch.object(sys, "argv", ["evaluate", "--scheme", "dhkem-x25519", "--release", "1", "--configurations", "", "--shared-dependencies", str(self.base)]):
            with self.assertRaisesRegex(ValueError, "wrong attempt"):evaluate.main()
            run.assert_not_called();collect.assert_not_called()
        timings=json.loads((consumer / ".local/dispatch-dependencies/preparation-timings.json").read_text())
        self.assertEqual(timings["phases"][-1]["status"], "failed")

    def test_only_intact_compatibility_mismatch_rebuilds_locally_with_evidence(self):
        consumer = self.base / "rebuilding-consumer"
        mismatch = shared.IncompatibleDependency(self.abi, {**self.abi, "headers": "other image"})
        with patch.object(evaluate, "ROOT", consumer),\
                patch.object(evaluate.shared_dependencies, "identity", return_value=self.source),\
                patch.object(evaluate.shared_dependencies, "compatibility", return_value=mismatch.consumer),\
                patch.object(evaluate.shared_dependencies, "destination", return_value=self.destination),\
                patch.object(evaluate.shared_dependencies, "restore", side_effect=mismatch),\
                patch.object(evaluate.urllib.request, "urlopen", return_value=io.BytesIO(b"pinned source archive")) as download,\
                patch.object(evaluate.subprocess, "run") as build,\
                patch.object(evaluate.workflow, "evaluate", return_value={"status":"complete"}) as collect,\
                patch.dict(os.environ, {"SHARED_OPENSSL_SHA256":self.digest}),\
                patch.object(sys, "argv", ["evaluate", "--scheme", "dhkem-x25519", "--release", "1", "--configurations", "", "--shared-dependencies", str(self.base)]),\
                patch("builtins.print"):
            evaluate.main()
        self.assertEqual(download.call_args.args[0], shared.RECIPES["openssl"]["url"])
        self.assertEqual(Path(build.call_args.args[0][1]).name, "build_openssl.py")
        support = collect.call_args.kwargs["supporting_evidence"]
        self.assertNotIn("shared-dependency.json", support)
        evidence = json.loads(support["shared-dependency-rebuild.json"].read_text())
        self.assertEqual(evidence["differing_fields"], ["headers"])
        self.assertEqual(evidence["source"], self.source)
        self.assertEqual(evidence["consumer_compatibility"], mismatch.consumer)
        self.assertEqual(collect.call_args.kwargs["memory_mode"], "full")
        self.assertFalse(self.root.exists())

    def test_each_consumer_runs_fresh_kats_and_derived_builds(self):
        for index, (rebuild, fail_kat) in enumerate(((False,False),(False,False),(False,True),(True,False),(True,True))):
            consumer = self.base / ("consumer" + str(index));commands = []
            def run(args, **kwargs):
                commands.append(args)
                if Path(args[1]).name == "check_liboqs.py":
                    Path(args[-1]).write_text('{"actual":"this consumer"}')
                    if fail_kat:raise subprocess.CalledProcessError(1, args)
            with patch.object(evaluate, "ROOT", consumer),\
                    patch.object(evaluate.shared_dependencies, "identity", return_value=self.source),\
                    patch.object(evaluate.shared_dependencies, "compatibility", return_value=self.abi),\
                    patch.object(evaluate.shared_dependencies, "destination", return_value=self.destination),\
                    patch.object(evaluate.shared_dependencies, "restore", return_value=(self.root, {"test": "manifest"}),
                        side_effect=shared.IncompatibleDependency(self.abi, {**self.abi,"headers":"different"}) if rebuild else None),\
                    patch.object(evaluate.urllib.request, "urlopen", return_value=io.BytesIO(b"pinned source archive")),\
                    patch.object(evaluate.subprocess, "run", side_effect=run),\
                    patch.object(evaluate.workflow, "evaluate", return_value={"status": "complete"}) as collect,\
                    patch.dict(os.environ, {"SHARED_LIBOQS_SHA256": self.digest}),\
                    patch.object(sys, "argv", ["evaluate", "--scheme", "frodokem", "--release", "anchor-research-v3", "--configurations", "", "--shared-dependencies", str(self.base)]),\
                    patch("builtins.print"):
                if fail_kat:
                    with self.assertRaises(subprocess.CalledProcessError):evaluate.main()
                    collect.assert_not_called()
                else:
                    evaluate.main()
                    self.assertEqual(collect.call_args.kwargs["memory_mode"], "full")
                    support = collect.call_args.kwargs["supporting_evidence"]
                    self.assertEqual(set(support), {"library-kats.json", "shared-dependency-rebuild.json" if rebuild else "shared-dependency.json", "preparation-timings.json"})
                    derived = [args for args in commands if Path(args[1]).name == "build_frodo_research.py"]
                    self.assertGreater(len(derived), 1)
                    self.assertEqual(len(derived), len(set(args[args.index("--configuration") + 1] for args in derived)))
            self.assertEqual(sum(Path(args[1]).name == "check_liboqs.py" for args in commands), 1)
            self.assertEqual(sum(Path(args[1]).name == "build_liboqs.py" for args in commands), int(rebuild))
            self.assertFalse(any(Path(args[1]).name == "build_openssl.py" for args in commands))


class SharedIdentityTests(unittest.TestCase):
    def environment(self, **changes):
        return {"GITHUB_REPOSITORY": "independent-lab/public-schemes", "GITHUB_REPOSITORY_ID": "987654321",
                "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2", **changes}

    def test_public_copy_uses_its_actual_repository_without_changing_publication_identity(self):
        inputs = [{"path": "fixture", "sha256": "b" * 64}]
        with patch.dict(os.environ, self.environment(), clear=True), \
                patch.object(shared.subprocess, "check_output", return_value="a" * 40 + "\n"), \
                patch.object(shared.publication, "inputs", return_value=inputs):
            identity = shared.identity()
        self.assertEqual(identity, {"repository": "independent-lab/public-schemes", "repository_id": "987654321",
                                   "commit": "a" * 40, "run_id": "123", "run_attempt": "2", "producer_sha256": c.digest(inputs)})
        official = shared.publication.source_identity("a" * 40, "123", "2")
        self.assertEqual(official["repository"], shared.publication.REPOSITORY)
        self.assertEqual(official["repository_id"], shared.publication.REPOSITORY_ID)

    def test_original_repository_is_still_supported(self):
        env = self.environment(GITHUB_REPOSITORY=shared.publication.REPOSITORY,
                               GITHUB_REPOSITORY_ID=shared.publication.REPOSITORY_ID)
        with patch.dict(os.environ, env, clear=True), \
                patch.object(shared.subprocess, "check_output", return_value="a" * 40), \
                patch.object(shared.publication, "inputs", return_value=[]):
            identity = shared.identity()
        self.assertEqual(identity["repository_id"], shared.publication.REPOSITORY_ID)

    def test_missing_or_malformed_repository_identity_fails_before_git(self):
        cases = [("GITHUB_REPOSITORY", value) for value in ("", "owner", "owner/repo/extra", "owner/..", "owner/repo\n")]
        cases += [("GITHUB_REPOSITORY_ID", value) for value in ("", "0", "0123", "-1", "1.0", "123\n")]
        for key, value in cases:
            with self.subTest(key=key, value=value), patch.dict(os.environ, self.environment(**{key: value}), clear=True), \
                    patch.object(shared.subprocess, "check_output") as git, self.assertRaisesRegex(ValueError, "repository name and numeric ID"):
                shared.identity()
            git.assert_not_called()
        env = self.environment(); env.pop("GITHUB_REPOSITORY_ID")
        with patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError): shared.identity()

    def test_commit_run_attempt_and_checkout_binding_remain_required(self):
        for key, value in (("GITHUB_SHA", "not-a-commit"), ("GITHUB_RUN_ID", "0"), ("GITHUB_RUN_ATTEMPT", "0")):
            with self.subTest(key=key), patch.dict(os.environ, self.environment(**{key: value}), clear=True), \
                    self.assertRaises(ValueError): shared.identity()
        with patch.dict(os.environ, self.environment(), clear=True), \
                patch.object(shared.subprocess, "check_output", return_value="b" * 40), \
                self.assertRaisesRegex(ValueError, "checked-out commit"):
            shared.identity()


if __name__ == "__main__":unittest.main()

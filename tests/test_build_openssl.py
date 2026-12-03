"""The compiler named in dependency evidence must be the configured compiler."""
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from crucible_schemes import catalogue as c

spec = importlib.util.spec_from_file_location("build_openssl", c.ROOT / "scripts/build_openssl.py")
builder = importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)


class OpenSSLCompilerTests(unittest.TestCase):
    def test_configure_and_receipt_use_the_same_resolved_compiler(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory);archive = root / "source.tar.gz";out = root / "build"
            with tarfile.open(archive, "w:gz") as target:
                item = tarfile.TarInfo("openssl-3.6.3/Configure");item.size = 7
                target.addfile(item, io.BytesIO(b"fixture"))
            compiler = str(Path(sys.executable).resolve())
            commands = []
            def run(command, cwd, check):
                commands.append(command)
                for name in ("libcrypto.a", "configdata.pm", "Makefile"):
                    (cwd / name).write_bytes(b"fixture build output")
            with patch.object(builder, "ARCHIVE_SHA256", builder.sha(archive)), \
                    patch.object(builder.shutil, "which", return_value=compiler), \
                    patch.object(builder.platform, "system", return_value="Linux"), \
                    patch.object(builder.platform, "machine", return_value="x86_64"), \
                    patch.object(builder.platform, "platform", return_value="test Linux runner"), \
                    patch.object(builder.subprocess, "run", side_effect=run), \
                    patch.object(builder.subprocess, "check_output", return_value="exact compiler version") as version, \
                    patch.object(sys, "argv", ["build", "--archive", str(archive), "--output", str(out)]), \
                    patch("builtins.print"):
                builder.main()
            record = json.loads((out / "artifact.json").read_text())
            self.assertIn("CC=" + compiler, commands[0])
            self.assertEqual(record["compiler_path"], compiler)
            version.assert_called_once_with([compiler, "--version"], text=True)
            self.assertEqual(record["commands"], commands)

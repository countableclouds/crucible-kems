"""Bounded test of the optional implementation, independent of liboqs builds."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

from crucible_schemes import catalogue as c, implementations


class CompactTransformTests(unittest.TestCase):
    def test_prefix_retry_and_transform(self):
        d = c.construction("ml-kem", "compressed-research-v4")
        self.assertEqual(implementations.select(d)["id"], "reference-v1")
        implementations.select(d, "compact-transform-v1")
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "libcrypto"], text=True)
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "prefix"
            subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-I", c.ROOT / "crucible_schemes/native_v3", "-I", c.ROOT / "implementations",
                            c.ROOT / "tests/fixtures/module-compact/prefix.c", *shlex.split(flags),
                            "-o", binary], check=True, timeout=90)
            subprocess.run([binary], check=True, timeout=30)

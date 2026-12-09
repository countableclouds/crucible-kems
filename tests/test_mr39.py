"""Compile the native adapter and compare all four wire outputs to revision 4."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

from crucible_schemes import catalogue, materialize

ROOT = catalogue.ROOT
TRANSCRIPT = "5cf5170fbdf6b5d83593265d2722cd4670639566f3144a867e5512a3582b72e8"


class MR39Tests(unittest.TestCase):
    def test_revision_four_transcript(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            definition = catalogue.construction("mr39")
            package = tmp / "package"
            materialize.prepare(definition, definition["configurations"][0], package)
            flags = subprocess.check_output(
                ["pkg-config", "--cflags", "--libs", "libcrypto"], text=True)
            binary = tmp / "conformance"
            subprocess.run([os.getenv("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-DRAND_bytes=mr39_test_random", "-I", str(ROOT / "evaluation/kemkit"),
                            "-I", str(package), str(package / "adapter.c"), str(package / "mr39_gabidulin.c"),
                            str(ROOT / "tests/fixtures/mr39/conformance.c"), *shlex.split(flags),
                            "-o", str(binary)], check=True)
            self.assertEqual(subprocess.check_output([binary], text=True).strip(), TRANSCRIPT)

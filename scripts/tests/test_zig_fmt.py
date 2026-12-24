"""Tests for scripts/hooks/zig_fmt.py with a fake toolchain in a scratch HOME."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "hooks", "zig_fmt.py"))
FAKE_ZIG = """#!/bin/sh
echo "$@" >> "$HOME/calls"
"""


class ZigFmtTest(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())
        self.src = os.path.join(self.home, "repo", "src")
        os.makedirs(self.src)
        self.file = os.path.join(self.src, "a.zig")
        open(self.file, "w").close()
        self.zon('.{ .minimum_zig_version = "0.17.1" }')

    def tearDown(self):
        shutil.rmtree(self.home)

    def zon(self, text):
        with open(os.path.join(self.home, "repo", "build.zig.zon"), "w") as f:
            f.write(text)

    def toolchain(self, version):
        zig = os.path.join(self.home, ".zr/toolchains/zig", version, "zig")
        os.makedirs(os.path.dirname(zig))
        with open(zig, "w") as f:
            f.write(FAKE_ZIG)
        os.chmod(zig, 0o755)

    def calls(self, path):
        payload = json.dumps({"tool_input": {"file_path": path}})
        result = subprocess.run([sys.executable, SCRIPT], input=payload, capture_output=True,
                                text=True, env=dict(os.environ, HOME=self.home))
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        log = os.path.join(self.home, "calls")
        if not os.path.exists(log):
            return []
        with open(log) as f:
            return f.read().splitlines()

    def test_formats_with_the_declared_version(self):
        self.toolchain("0.17.1")
        self.assertEqual(self.calls(self.file), [f"fmt {self.file}"])

    def test_does_nothing_without_the_declared_version(self):
        self.toolchain("0.15.2")
        self.assertEqual(self.calls(self.file), [])

    def test_does_nothing_without_a_declaration(self):
        self.toolchain("0.17.1")
        self.zon(".{}")
        self.assertEqual(self.calls(self.file), [])

    def test_ignores_other_files(self):
        self.toolchain("0.17.1")
        self.assertEqual(self.calls(os.path.join(self.home, "repo", "build.zig.zon")), [])
        self.assertEqual(self.calls(os.path.join(self.src, "missing.zig")), [])


if __name__ == "__main__":
    unittest.main()

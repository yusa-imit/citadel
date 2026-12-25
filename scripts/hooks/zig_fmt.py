#!/usr/bin/env python3
"""PostToolUse: run zig fmt on an edited .zig file with the toolchain its repo declares.

Another version of zig would rewrite syntax it does not know, so without the declared toolchain in
~/.zr/toolchains/zig this does nothing.
"""
import json
import os
import re
import subprocess
import sys


def declared_zig(path):
    """The zig binary for the nearest build.zig.zon above `path`, or None."""
    root = os.path.dirname(os.path.realpath(path))
    while root != "/":
        zon = os.path.join(root, "build.zig.zon")
        if os.path.exists(zon):
            with open(zon) as f:
                wanted = re.search(r'minimum_zig_version\s*=\s*"([0-9.]+)"', f.read())
            if not wanted:
                return None
            zig = os.path.expanduser(f"~/.zr/toolchains/zig/{wanted.group(1)}/zig")
            return zig if os.path.exists(zig) else None
        root = os.path.dirname(root)
    return None


data = json.load(sys.stdin)
path = (data.get("tool_input") or {}).get("file_path", "") or ""
if not path.endswith(".zig") or not os.path.exists(path):
    sys.exit(0)
zig = declared_zig(path)
if zig:
    r = subprocess.run([zig, "fmt", path], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"zig fmt failed for {path}: {r.stderr.strip()[:500]}", file=sys.stderr)
sys.exit(0)

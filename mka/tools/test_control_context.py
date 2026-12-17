#!/usr/bin/env python3
"""Regression test of the native touch context policy; no game data required."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from patch_combat_hud import CONTEXT_HEADER


class ContextPolicyTest(unittest.TestCase):
    def test_profile_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "touch_control_context.h").write_text(CONTEXT_HEADER)
            (root / "test.cpp").write_text(r'''
#include "touch_control_context.h"
using touch::control_context::UseCustom;
static_assert(!UseCustom(true, false, false, false));
static_assert(!UseCustom(true, false, true, false));
static_assert(!UseCustom(true, true, true, false));
static_assert( UseCustom(true, true, false, false));
static_assert(!UseCustom(false, true, false, false));
static_assert( UseCustom(true, false, true, true));
static_assert(!UseCustom(false, false, true, true));
int main() { return 0; }
''')
            exe = root / "context_test"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17",
                            "-Wall", "-Wextra", "-Werror", str(root / "test.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    unittest.main()

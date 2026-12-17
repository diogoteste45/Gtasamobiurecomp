#!/usr/bin/env python3
"""Regression test of the native touch context policy; no game data required."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from patch_combat_hud import CONTEXT_HEADER, LAYOUT, CONTROL
from patch_android_locale import LOCALE, PT


class ContextPolicyTest(unittest.TestCase):
    def test_shoulder_locations(self):
        places = re.findall(r"\{\s*([\d.]+)f,\s*([\d.]+)f,\s*([\d.]+)f", LAYOUT)
        rb, lb, lt, rt = [tuple(map(float, p)) for p in places[4:8]]
        self.assertLess(lb[0], 0.5)
        self.assertLess(lt[0], 0.5)
        self.assertGreater(rb[0], 0.5)
        self.assertGreater(rt[0], 0.5)
        self.assertLess(lb[1], lt[1])
        self.assertLess(rb[1], rt[1])
        self.assertIn('{"RB","LB","LT","RT"}', CONTROL)

    def test_centered_settings_and_face_badges(self):
        places = re.findall(r"\{\s*([\d.]+)f,\s*([\d.]+)f,\s*([\d.]+)f", LAYOUT)
        self.assertEqual(float(places[10][0]), 0.5)
        self.assertIn('face[]={"A","B","X","Y"}', CONTROL)
        self.assertIn("cy-hh-r*.70f", CONTROL)

    def test_phone_locale(self):
        self.assertEqual(PT["SETTINGS"], "Configurações")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code = '#include <atomic>\n#include <string_view>\n' + LOCALE + r'''
#include <cassert>
int main() {
    assert(LocaleIndex("pt") == 5);
    assert(LocaleIndex("es") == 3);
    assert(LocaleIndex("en") == -1);
    assert(LocaleIndex("ja") == -2);
}
'''
            (root / "test.cpp").write_text(code)
            exe = root / "locale_test"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17",
                            "-Wall", "-Wextra", "-Werror", str(root / "test.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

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
#include <cassert>
int main() {
    using namespace touch::scene;
    Opened("screen_engine.ssf");
    Opened("fightfx1.mbx");
    assert(requested == Mode::Menu);
    Opened("ART/KART_TRACK_example.ssf");
    assert(requested == Mode::Motor);
    Opened("screen_engine.ssf");
    assert(requested == Mode::Motor);
    Opened("shell_music.mbx");
    assert(requested == Mode::Menu);
    Opened("bg_preview.mbx");
    assert(requested == Mode::Menu);
    Opened("fighter_a.mbx");
    assert(requested == Mode::Preparing);
    Opened("fighter_b.mbx");
    Opened("bg_stage.mbx");
    assert(requested == Mode::Combat);
    Opened("screen_engine.ssf");
    assert(requested == Mode::Combat);
    Opened("ladder.ssf");
    assert(requested == Mode::Menu);
    Opened("fighter_test.mbx");
    Opened("pselart.ssf");
    Opened("bg_preview.mbx");
    assert(requested == Mode::Menu);
}
''')
            exe = root / "context_test"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17",
                            "-Wall", "-Wextra", "-Werror", str(root / "test.cpp"),
                            "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    unittest.main()


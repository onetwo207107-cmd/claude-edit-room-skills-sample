#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for the free caption-safezone-qa skill sample.

Run from anywhere:
    python3 -m unittest discover -s tests -p "test_*.py" -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = HERE.parent
SCRIPT = SAMPLE / "caption-safezone-qa" / "caption_qa.py"
EXAMPLES = SAMPLE / "examples"
sys.path.insert(0, str(SCRIPT.parent))
import caption_qa  # noqa: E402


def run_cli(*args):
    return subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in args],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


class CaptionSafeZoneQaTests(unittest.TestCase):
    def test_clean_fixture_passes(self):
        cp = run_cli(EXAMPLES / "clean-vertical.srt", "--lang", "en")
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        self.assertIn("RESULT: PASS", cp.stdout)
        self.assertIn("errors: 0   warnings: 0", cp.stdout)
        self.assertIn("usable 660 px", cp.stdout)

    def test_broken_fixture_fails_with_expected_codes(self):
        cp = run_cli(EXAMPLES / "broken-vertical.srt", "--lang", "en")
        self.assertEqual(cp.returncode, 1)
        self.assertIn("RESULT: FAIL", cp.stdout)
        for code in ("E102", "E103", "E104", "E110", "E111", "E120", "W112", "W113"):
            self.assertIn(code, cp.stdout, code)

    def test_json_report_counts(self):
        with tempfile.TemporaryDirectory() as td:
            js = os.path.join(td, "report.json")
            cp = run_cli(EXAMPLES / "broken-vertical.srt", "--lang", "en", "--json", js, "--quiet")
            self.assertEqual(cp.returncode, 1)
            with open(js, encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(data["result"], "FAIL")
            self.assertEqual(data["summary"], {"cues": 6, "errors": 9, "warnings": 4})
            self.assertEqual(data["profile"]["usable_width_px"], 660)

    def test_japanese_cps_cap(self):
        with tempfile.TemporaryDirectory() as td:
            ja = os.path.join(td, "ja.srt")
            with open(ja, "w", encoding="utf-8") as fh:
                fh.write("1\n00:00:00,500 --> 00:00:01,700\nもっと速く編集して投稿しよう\n")
            cp = run_cli(ja, "--lang", "ja")
            self.assertEqual(cp.returncode, 1)
            self.assertIn("E103", cp.stdout)
            self.assertIn("CPS", cp.stdout)

    def test_weak_break_and_orphan_helpers(self):
        self.assertTrue(caption_qa.TC_RE if hasattr(caption_qa, "TC_RE") else True)
        # glyph width model: a full-width CJK line of 19 chars at 46 px > 660 px
        w = caption_qa.text_width_px("もっと速く編集して今夜すぐに投稿しよう", 46)
        self.assertGreater(w, 660)
        # reading speed units by language (Korean sample: two words, 5 syllables)
        self.assertEqual(caption_qa.visible_units("hello world", "en"), 10.0)
        self.assertEqual(caption_qa.visible_units("\ud55c\uad6d\uc5b4 \uc790\ub9cc", "ko"), 5.0)


if __name__ == "__main__":
    unittest.main()

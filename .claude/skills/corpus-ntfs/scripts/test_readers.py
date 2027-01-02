#!/usr/bin/env python3
"""Tests of readers_table.py, mistakes.py, ntfsread.py and wrongreaders.py. From the repository root: python3 .claude/skills/corpus-ntfs/scripts/test_readers.py
The tests run on Linux (WSL) only; on Windows they are skipped. Those that need the image store are skipped where it is not there."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

if sys.platform == "win32":
    if __name__ == "__main__":
        print("test_readers: runs on Linux only (WSL); skipped")
        sys.exit(0)
    raise unittest.SkipTest("runs on Linux only (WSL)")

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
import mistakes  # noqa: E402
import readers_table  # noqa: E402

CHECK = """DIFF  sleuthkit missing        '/cases/A/subject': server there, sleuthkit None
sleuthkit: 10 values in 2 entries compared, 1 differ, 0 of them explained
known ntfs3     refused readlink: Invalid argument 1 times ('/x'): why
ntfs3: 9 values in 2 entries compared, 1 differ, 1 of them explained
records: 8 values in 2 entries compared, 0 differ, 0 of them explained
DIFF  libfsntfs unread: no volume
"""


class Table(unittest.TestCase):
    def test_verdicts(self):
        v = readers_table.verdicts(CHECK)
        self.assertEqual(v["records"], ("same", "8", "0"))
        self.assertTrue(v["sleuthkit"][0].startswith("differs: missing 1 (/cases/A/subject)"))
        self.assertTrue(v["ntfs3"][0].startswith("same (known:"))
        self.assertTrue(v["libfsntfs"][0].startswith("cannot read"))
        self.assertNotIn("job", v)


class Mistakes(unittest.TestCase):
    def test_every_aimed_case_has_a_known_mistake(self):
        text = (REPO / "catalog" / "ntfs" / "cases.jsonl").read_text(encoding="utf-8")
        cases = {json.loads(line)["id"] for line in text.split("\n") if line.strip()}
        for f in (REPO / "catalog" / "ntfs" / "designs").glob("*.json"):
            for case in set(json.loads(f.read_text(encoding="utf-8")).get("shows") or {}) & cases:   # a design may still show a removed case
                named = mistakes.of(f.stem, case)
                self.assertTrue(named, f"{f.stem} {case}")
                for m in named:
                    self.assertTrue(m.startswith("judged: ") or m == "no-replay" or m in mistakes.ALL, f"{case}: {m}")

    def test_every_mistake_applies_and_has_a_docstring(self):
        import wrongreaders
        for name, f in mistakes.ALL.items():
            self.assertTrue(f.__doc__, name)
            wrongreaders.module(name)


class Kinds(unittest.TestCase):
    def setUp(self):
        import wrongreaders
        self.w = wrongreaders

    def reading(self, **tree):
        return {"volume": {"label": "L"}, "tree": {"/" + k: v for k, v in tree.items()}}

    def test_two_failures_are_no_difference(self):
        self.assertEqual(self.w.differences(self.reading(a={"fails": "x"}), self.reading(a={"fails": "y"})), {})
        self.assertEqual(self.w.differences({"refused": "x"}, {"refused": "y"}), {})

    def test_a_failed_folder_whose_wrong_listing_is_the_base_is_a_gate(self):
        base = self.reading(a={"type": "dir"}, b={"type": "file"})
        right = self.reading(a={"type": "dir", "fails": "x"})
        d = self.w.differences(right, base)
        self.assertEqual(self.w.kind_of(d, right, base, base), "gate")

    def test_the_careless_reader_drops_the_layout_checks(self):
        self.assertIn("lznt-limit", self.w.module("fixed-split", True).OFF)
        self.assertNotIn("lznt-limit", self.w.module("fixed-split").OFF)


class Stored(unittest.TestCase):
    def setUp(self):
        import wrongreaders
        self.w = wrongreaders
        try:
            self.there = wrongreaders.stored("ntfs-val-srv-base") is not None
        except Exception:  # noqa: BLE001
            self.there = False
        if not self.there:
            self.skipTest("the image store is not here")

    def test_base_agrees_and_a_broken_image_shows_its_mistake(self):
        import fixturelib as fl
        with tempfile.TemporaryDirectory() as d:
            base = fl.unpack_image(self.w.stored("ntfs-val-srv-base"), Path(d) / "base")
            self.assertEqual(self.w.against_view("ntfs-val-srv-base", base), [])
        rows, bad, _ = self.w.one("ntfs-dmg-record-010")
        self.assertEqual(bad, [])
        self.assertEqual({r[3] for r in rows}, {"other data"})


if __name__ == "__main__":
    unittest.main()

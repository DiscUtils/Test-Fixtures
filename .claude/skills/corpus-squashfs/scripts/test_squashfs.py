"""Tests of the SquashFS steps of phase 2: what counts as a proof, and that the tables, the designs and the readers name each other. Run in WSL:
python3 -B .claude/skills/corpus-squashfs/scripts/test_squashfs.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools/corpus/phase2"), str(REPO / "tools/corpus/common")]
import breaks  # noqa: E402
import built  # noqa: E402
import wrongreaders as w  # noqa: E402

CATALOG = REPO / "catalog/squashfs"


def tree(handles=None, **f):
    return {"": {"export": {} if handles is None else handles}, "/": {"type": "dir", "errors": []}, "/f": {"type": "file", "errors": [], **f}}


class Verdict(unittest.TestCase):
    good = tree(content=[(0, "aa")])

    def test_other_data(self):
        self.assertEqual(w.verdict(self.good, tree(content=[(0, "bb")]))[0], w.OTHER)

    def test_a_read_that_fails_is_no_other_data(self):
        self.assertEqual(w.verdict(self.good, tree(errors=[("content", "EIO")]))[0], w.REFUSES)

    def test_a_handle_that_does_not_open_is_no_other_data(self):
        self.assertEqual(w.verdict(self.good, tree({3: "EIO"}, content=[(0, "aa")]))[0], w.REFUSES)

    def test_a_handle_that_opens_another_file(self):
        self.assertEqual(w.verdict(self.good, tree({3: 4}, content=[(0, "aa")]))[0], w.OTHER)

    def test_zeros_where_linux_fails_prove_nothing(self):
        self.assertEqual(w.verdict(tree(errors=[("content", "EIO")]), tree(content=[(0, "zeros")]))[0], w.NOTHING)

    def test_data_where_linux_fails(self):
        self.assertEqual(w.verdict(tree(errors=[("content", "EIO")]), tree(content=[(0, "bb")]))[0], w.OTHER)

    def test_the_unbroken_volume_is_right_data(self):
        self.assertEqual(w.verdict({}, self.good, self.good)[0], w.RIGHT)


class Tables(unittest.TestCase):
    def test_every_reader_that_is_named_exists(self):
        named = {r for x in w.named().values() for r in x} | {b["reader"] for b in breaks.BREAKS.values() if b["reader"]}
        self.assertEqual(named - set(w.readers()), set())

    def test_the_breaks_are_cases_with_designs(self):
        cases = {json.loads(x)["id"] for x in (CATALOG / "cases.jsonl").read_text(encoding="utf-8").splitlines()}
        self.assertEqual(set(breaks.BREAKS) - cases, set())
        self.assertEqual([c for c in breaks.BREAKS if not (CATALOG / "designs" / f"{c.lower()}.json").is_file()], [])

    def test_the_break_tables_have_the_breaks(self):
        for name in ("break-shows.tsv", "break-plan.tsv"):
            lines = (CATALOG / name).read_text(encoding="utf-8").split("\n")[1:-1]
            self.assertEqual({x.split("\t")[0] for x in lines}, set(breaks.BREAKS))

    def test_no_text_is_taken_for_a_placeholder(self):
        for f in (CATALOG / "designs").glob("squashfs-*.json"):
            for s in json.loads(f.read_text(encoding="utf-8"))["source"]:
                if s["argv"][0] == "ln" and len(s["argv"]) > 4:          # ln -s -- TARGET LINK; a hard link has paths only
                    self.assertIsNone(re.search(r"\$[A-Z]", s["argv"][3]), f.name)


class WhatDiffers(unittest.TestCase):
    """`differs` on trees as `shown` gives them"""
    def differs(self, right, wrong):
        with unittest.mock.patch.object(w, "shown", lambda t: t):
            return w.differs(right, wrong)

    @staticmethod
    def file(content, size=8192, fails=frozenset()):
        return {"/f": {"type": "file", "size": size, "content": content, "fails": set(fails), "broke": None}}

    def test_zeros_for_data_are_silent_zeros(self):
        self.assertEqual(self.differs(self.file([(0, "aa"), (4096, "bb")]), self.file([(0, "aa"), (4096, "zeros")])), ({"content"}, True))

    def test_other_bytes_are_not(self):
        self.assertEqual(self.differs(self.file([(0, "aa")]), self.file([(0, "bb")])), ({"content"}, False))

    def test_a_missing_name_and_another_size(self):
        self.assertEqual(self.differs(self.file([]), {})[0], {"names"})
        self.assertEqual(self.differs(self.file([]), self.file([], size=1))[0], {"size"})


class Built(unittest.TestCase):
    LOG = "== a\nnew-fixture: a: created 5 files in images\nbuild a: a-img0.vhdx built and logged\n"

    def test_a_failed_observation_is_an_error(self):
        bad = built.summary(self.LOG + "regen-fixture a: observe: observe a: no end of the job in 120 s\n", lambda s: True)[0]
        self.assertEqual(list(bad), ["a"])

    def test_an_image_that_is_in_the_way(self):
        self.assertEqual(list(built.summary("== a\nnew-fixture: a is taken: a-img0.vhdx in images\n", lambda s: True)[0]), ["a"])

    def test_no_record_is_not_clean(self):
        self.assertEqual(built.summary(self.LOG, lambda s: False)[0], {"a": ["no record of a finished build"]})

    def test_clean(self):
        good = self.LOG + "regen-fixture a: 5 file(s) written and validated\nlint-fixture: 1 fixture(s), 1 problem(s) [fill-left]\n"
        self.assertEqual(built.summary(good, lambda s: True)[0], {})


class Gap(unittest.TestCase):
    """The editor's gap: Linux's rules of where things are (the Right reader) give the same tree before and after it"""

    def setUp(self):
        tool = next(Path("/opt/corpus/tools").glob("squashfs-tools-4.7*/bin/mksquashfs"), None)
        if tool is None:
            self.skipTest("no mksquashfs")
        self.dir = Path(tempfile.mkdtemp(dir="/run"))
        self.addCleanup(shutil.rmtree, self.dir)
        (self.dir / "s").mkdir()
        for name, n in (("a", 16384), ("m", 8192), ("t", 100)):
            (self.dir / "s" / name).write_bytes(os.urandom(n))
        self.img = self.dir / "x.sqfs"
        subprocess.run([tool, self.dir / "s", self.img, "-noappend", "-quiet", "-no-progress", "-b", "4096", "-noI", "-noD", "-noF", "-noX", "-noId"], check=True, stdout=subprocess.DEVNULL)

    def edit(self, *a):
        return subprocess.run([sys.executable, "-B", str(HERE / "sqfsedit.py"), str(self.img), *map(str, a)], capture_output=True, text=True)

    def test_the_tree_stays(self):
        before = w.look(self.img, w.Right)
        self.assertEqual(self.edit("gap", 16480, 1 << 20).returncode, 0)
        self.assertEqual(w.look(self.img, w.Right), before)

    def test_a_place_that_cannot_take_it(self):
        data = self.img.read_bytes()
        for at, n, why in ((200, 1 << 20, "inside the blocks"), (24700, 1 << 20, "inside fragment block"), (16480, 1 << 33, "does not fit 4 bytes"),
                           (16480, 0, "must lie"), (50, 4096, "must lie")):
            r = self.edit("gap", at, n)
            self.assertEqual((r.returncode, why in r.stderr), (1, True), r.stderr)
        self.assertEqual(self.img.read_bytes(), data)


if __name__ == "__main__":
    unittest.main()

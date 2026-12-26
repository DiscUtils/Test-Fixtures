#!/usr/bin/env python3
"""Tests of blind-review.py: the ways a lister names a source, and `listed_by` from the groups to the verdicts.

Usage:  python tools/corpus/common/tests/audit/test_blind.py     (Python 3.9+; works in a temporary folder)
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "blind-review.py"
SOURCES = {   # what the lister wrote, for line 2 of linux's fs/a.c: the source that is kept, or None
    "linux:fs/a.c:2": "linux:fs/a.c:2",
    "linux:fs/a.c:2-3": "linux:fs/a.c:2-3",
    "v7.3:fs/a.c:2": "linux:fs/a.c:2",
    "v7.3/fs/a.c:2": "linux:fs/a.c:2",
    "linux:v7.3/fs/a.c:2": "linux:fs/a.c:2",
    "linux/v7.3/fs/a.c:2": "linux:fs/a.c:2",
    "linux:fs/a.c:2:5": "linux:fs/a.c:2",
    "linux:fs/a.c:2 (see :300)": "linux:fs/a.c:2",
    "linux:../../one/v1/same.c:2": None,
    "v1/same.c:2": None,                     # two trees have this version and this file
    "other:fs/a.c:2": None,
    "linux:fs/a.c": None,
    "linux:fs/none.c:2": None,
}
QUOTE = "return size_of(entry);"
with tempfile.TemporaryDirectory() as t:
    root = Path(t).resolve()
    trees = {"linux": "v7.3", "one": "v1", "two": "v1"}
    for name, tag in trees.items():
        (root / "src" / name / tag / "fs").mkdir(parents=True)
        (root / "src" / name / tag / ("fs/a.c" if name == "linux" else "same.c")).write_text(f"int f(void)\n{QUOTE}\n}}\n", encoding="utf-8")
    (root / "catalog" / "t").mkdir(parents=True)
    (root / "catalog" / "t" / "sources.json").write_text(json.dumps({"sources": [{"name": n, "tag": v} for n, v in trees.items()]}), encoding="utf-8")
    state, out = root / ".corpus-work" / "t" / "blind" / "1", root / "lister"
    (state / "list" / "l01").mkdir(parents=True)
    out.mkdir()
    (state / "list" / "l01" / "unit.json").write_text(json.dumps({"model": "sonnet", "cwd": str(out), "folder": str(out)}), encoding="utf-8")
    (out / "material.json").write_text("[]", encoding="utf-8")
    (out / "DONE").write_text("", encoding="utf-8")
    (out / "needs.jsonl").write_text("".join(json.dumps({"kind": "value", "need": s, "wrong": "w", "source": s, "quote": QUOTE}) + "\n" for s in SOURCES), encoding="utf-8")

    def run(step):
        p = subprocess.run([sys.executable, str(SCRIPT), "--fs", "t", "--src-root", str(root / "src"), step], cwd=root, capture_output=True, text=True,
                           env={**os.environ, "PYTHONUTF8": "1"}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        assert p.returncode == 0, p.stderr
        return p.stdout

    run("check")
    got = {n["need"]: n["source"] for n in map(json.loads, (state / "needs.jsonl").read_text(encoding="utf-8").splitlines())}
    bad = [f"{s}: {got.get(s)}, expected {want}" for s, want in SOURCES.items() if got.get(s) != want]

    (state / "groups.tsv").write_text("group\tneeds\tworkers\ttitle\nG001\t5\t3\tone\nG002\t1\t1\ttwo\nlines\n", encoding="utf-8")
    (state / "judge" / "j01").mkdir(parents=True)
    (state / "judge" / "j01" / "verdicts.jsonl").write_text('{"group": "G001", "verdict": "held"}\n{"group": "G002", "verdict": "gap", "severity": "major"}\n', encoding="utf-8")
    run("result")
    by = [json.loads(x)["listed_by"] for x in (state / "verdicts.jsonl").read_text(encoding="utf-8").splitlines()]
    bad += [] if by == [3, 1] else [f"listed_by: {by}"]
print("\n".join(bad) or f"{len(SOURCES) + 1} tests passed")
sys.exit(bool(bad))

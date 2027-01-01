#!/usr/bin/env python3
"""Tests of blind-review.py: the briefs cut from the shipped kinds/gaps.md, the ways a lister names a source, what counts as held, and
`listed_by` from the groups to the verdicts.

Usage:  python tools/corpus/common/tests/audit/test_blind.py     (Python 3.9+; works in a temporary folder)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "blind-review.py"
GAPS = Path(".claude/skills/corpus-unit/kinds/gaps.md")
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

    (root / GAPS.parent).mkdir(parents=True)
    shutil.copy(SCRIPT.parents[3] / GAPS, root / GAPS)
    case = {"id": "T-VAL-DIR-001", "class": "VAL", "area": "DIR", "scenario": "one entry", "mistake": "lists none", "pointers": ["linux:fs/a.c:2"],
            "build": [{"by": "writer", "writer": "w", "options": ["-x"]}, {"by": "field-edit", "base": "fresh image", "edits": [{"field": "len", "offset": 4}]}]}
    (root / "catalog" / "t" / "cases.jsonl").write_text(json.dumps(case) + "\n", encoding="utf-8")

    def run(step, *more, ok=True):
        p = subprocess.run([sys.executable, str(SCRIPT), "--fs", "t", "--src-root", str(root / "src"), step, *more], cwd=root, capture_output=True, text=True,
                           env={**os.environ, "PYTHONUTF8": "1"}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        assert (p.returncode == 0) == ok, p.stdout + p.stderr
        return p.stdout + p.stderr

    def brief(step, unit, *says):
        """what is wrong with a unit's brief: a part of another heading, a place not filled, or a text of `says` that is not in it"""
        text = (state / step / unit / "brief.md").read_text(encoding="utf-8")
        return [f"brief {step}: {x}" for x in re.findall(r"^## .*|\{[a-z]+\}", text, re.M) + [f"no {s!r}" for s in says if s not in text]]

    run("check")
    got = {n["need"]: n["source"] for n in map(json.loads, (state / "needs.jsonl").read_text(encoding="utf-8").splitlines())}
    bad = [f"{s}: {got.get(s)}, expected {want}" for s, want in SOURCES.items() if got.get(s) != want]

    kept = [json.loads(x) for x in (state / "needs.jsonl").read_text(encoding="utf-8").splitlines()]
    run("match")
    bad += brief("match", "m01", "candidates.tsv`", "match/m01/needs.jsonl", "index.tsv", "/view/<ID>.json")
    index = (state / "index.tsv").read_text(encoding="utf-8").splitlines()
    bad += [] if index == ["id\tscenario\tmistake\tbuild\tpointers", "T-VAL-DIR-001\tone entry\tlists none\tw -x; edit fresh image: len@4\tlinux:fs/a.c:2"] else [f"index: {index}"]
    bad += [] if json.loads((state / "view" / "T-VAL-DIR-001.json").read_text(encoding="utf-8")) == case else ["view: not the case"]
    said = ["held\tT-VAL-DIR-001\tr", "held\ta form of the candidates\tr", "absent\t\tr"] + ["not-a-need\t\tr"] * (len(kept) - 3)
    (state / "match" / "m01" / "match.tsv").write_text("".join(f"{n['n']}\t{s}\n" for n, s in zip(kept, said)), encoding="utf-8")
    run("verdicts")
    open_ = [(n["n"], n["verdict"]) for n in map(json.loads, (state / "open.jsonl").read_text(encoding="utf-8").splitlines())]
    bad += [] if open_ == [(kept[1]["n"], "partly"), (kept[2]["n"], "absent")] else [f"open: {open_}; held counts only with a case"]
    run("group")
    bad += brief("group", "g01", "open.tsv")
    for groups, ok in (([[kept[1]["n"]]], False), ([[kept[1]["n"]], [kept[2]["n"]]], True)):
        (state / "group" / "g01" / "groups.jsonl").write_text("".join(json.dumps({"title": "t", "needs": g}) + "\n" for g in groups), encoding="utf-8")
        run("judge", ok=ok)
    bad += brief("judge", "j01", "judge/j01/groups.jsonl", "judge/j01/verdicts.jsonl", "candidates.tsv")
    (root / "plan.json").write_text(json.dumps([{"unit": "l02", "name": "a careful engineer", "lens": "who reads code", "material": ["linux:fs/a.c"]}]), encoding="utf-8")
    run("list", "--plan", "plan.json")
    bad += brief("list", "l02", "You are a careful engineer, who reads code.", "lines 1 to 4 (cite as `linux:fs/a.c:<line>`)", '{"kind"')
    text = (root / GAPS).read_text(encoding="utf-8")
    for change, says in ((("{lens}", "a lens"), "no place for lens"), (("## Part list", "## Part other"), "no part `list`")):
        (root / GAPS).write_text(text.replace(*change), encoding="utf-8")
        said = run("list", "--plan", "plan.json", ok=False)
        bad += [] if says in said else [f"a changed kind file: {said}"]

    (state / "groups.tsv").write_text("group\tneeds\tworkers\ttitle\nG001\t5\t3\tone\nG002\t1\t1\ttwo\nlines\n", encoding="utf-8")
    (state / "judge" / "j01" / "verdicts.jsonl").write_text('{"group": "G001", "verdict": "held"}\n{"group": "G002", "verdict": "gap", "severity": "major"}\n', encoding="utf-8")
    run("result")
    by = [json.loads(x)["listed_by"] for x in (state / "verdicts.jsonl").read_text(encoding="utf-8").splitlines()]
    bad += [] if by == [3, 1] else [f"listed_by: {by}"]
print("\n".join(bad) or "ALL PASSED")
sys.exit(bool(bad))

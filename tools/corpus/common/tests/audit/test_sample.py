#!/usr/bin/env python3
"""Tests of audit-sample.py: what the sample draws and hides, and the rates over the verdicts.

Usage:  python tools/corpus/common/tests/audit/test_sample.py     (Python 3.9+; works in a temporary folder)
"""
import collections
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "audit-sample.py"
bad = []


def that(ok, what, got=""):
    if not ok:
        bad.append(f"{what}: {got}")


def lines(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def save(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    out = root / ".corpus-work" / "t" / "sample" / "1"

    def run(*args):
        return subprocess.run([sys.executable, str(SCRIPT), "--fs", "t", *map(str, args)], cwd=root, capture_output=True, text=True,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    names = [f"T-VAL-DIR-{n:03d}" for n in range(1, 41)] + ["T-DMG-DIR-041", "T-GRD-LOG-001", "T-CHK-LOG-002", "T-CHK-LOG-003"]
    more = {"DMG": {"cause": {"kind": "a", "key": "k"}}, "GRD": {"guard": {"kind": "loop", "structure": "s"}}, "CHK": {"check": {"kind": "magic", "of": "s"}}}
    save(root / "catalog" / "t" / "cases.jsonl", [{"id": i, "class": i[2:5], "area": i[6:9], "scenario": f"form {i[6:]}", **more.get(i[2:5], {}), "expected": {"result": "r"}} for i in names])
    (root / "images" / "t").mkdir(parents=True)
    that(run().returncode == 2, "nothing to draw from")

    def manifest(name, ids):
        (root / "images" / "t" / f"{name}.manifest.json").write_text(json.dumps({"images": [{"role": "image", "file": f"{name}.vhdx"}],
                                                                                 "expect": {"open": "yes", "cases": [{"id": i, "answer": "a"} for i in ids]}}), encoding="utf-8")

    manifest("one", names[:-1])                            # the last case has no fixture
    manifest("two", names[:1])
    p = run("--size", 10)
    asked, answers = lines(out / "sample.jsonl"), lines(out / "answers.jsonl")
    ids = [x["id"] for x in answers]
    that(p.returncode == 0 and len(set(ids)) == 10 and [x["n"] for x in asked] == [x["n"] for x in answers] == list(range(1, 11)), "ten different cases", p.stderr + str(ids))
    that({i[2:5] for i in ids} == {"VAL", "DMG", "GRD", "CHK"} and names[-1] not in ids, "every class, and only finished cases", ids)
    that(all(x["id"] == y["id"][:2] + y["id"][6:] == x["record"]["id"] for x, y in zip(asked, answers)), "the asked name has no class", asked[0])
    that(not any(k in x["record"] for x in asked for k in ("class", "cause", "guard", "check", "expected")) and not any(c in json.dumps(asked) for c in ("DMG", "GRD", "CHK", "VAL")),
         "the asked record tells neither class nor answer")
    that(all({**y["record"], **{k: v for k, v in x["record"].items() if k != "id"}}.keys() >= {"class", "expected", "scenario"} and y["expect"]["open"] == "yes" for x, y in zip(asked, answers)),
         "the answers hold what was taken out", answers[0])
    before = (out / "sample.jsonl").read_bytes()
    run("--size", 10)
    that(before == (out / "sample.jsonl").read_bytes(), "the same seed draws the same sample")
    run("--size", 10, "--seed", 2)
    that(before != (out.parent / "2" / "sample.jsonl").read_bytes(), "another seed draws another")
    run("--size", 1, "--out", root / "few")
    that(collections.Counter(x["record"]["class"] for x in lines(root / "few" / "answers.jsonl")) == {"VAL": 1, "DMG": 1, "GRD": 1, "CHK": 1}, "a small sample still has every class")
    run("--size", 500, "--out", root / "all")
    that(len(lines(root / "all" / "answers.jsonl")) == len(names) - 1, "a sample larger than the set is the set")

    GOOD = [{"n": x["n"], "id": x["id"], "verdict": "correct", "severity": None} for x in asked]
    at = next(n for n, i in enumerate(ids) if i[2:5] == "GRD")
    other = [n for n in range(10) if n != at]
    mixed = [dict(v) for v in GOOD]
    mixed[at].update(verdict="error", severity="major")
    mixed[other[0]].update(verdict="error", severity="minor")
    mixed[other[1]].update(verdict="cannot-tell")
    mixed[other[2]].update(verdict="cannot-tell")
    save(out / "verdicts.jsonl", mixed)
    p = run("--rates")
    that(p.returncode == 0 and p.stdout.splitlines()[:3] == ["10 case(s): 6 correct, 1 major, 1 minor, 2 cannot tell", "all errors: 25% (95% interval 7% to 59%)", "major errors: 12% (95% interval 2% to 47%)"]
         and "  GRD: 1 of 1 wrong, 1 major" in p.stdout, "the rates leave out what nobody can tell", p.stdout + p.stderr)
    save(out / "verdicts.jsonl", GOOD)
    that("all errors: 0% (95% interval 0% to 28%)" in run("--rates").stdout, "no error found is not no error")
    save(out / "verdicts.jsonl", [{**v, "verdict": "cannot-tell"} for v in GOOD])
    p = run("--rates")
    that(p.returncode == 0 and "interval" not in p.stdout, "no rate when nothing could be judged", p.stdout + p.stderr)
    for what, rows in (("a line missing", GOOD[1:]), ("another order", GOOD[::-1]), ("an unknown verdict", [{**GOOD[0], "verdict": "wrong"}, *GOOD[1:]]),
                       ("an error without severity", [{**GOOD[0], "verdict": "error"}, *GOOD[1:]]), ("a severity without error", [{**GOOD[0], "severity": "minor"}, *GOOD[1:]])):
        save(out / "verdicts.jsonl", rows)
        that(run("--rates").returncode == 1, f"verdicts with {what} are refused")
    manifest("two", ["T-VAL-DIR-999"])
    p = run()
    that(p.returncode == 1 and "T-VAL-DIR-999" in p.stderr, "a finished case that the catalog does not have", p.stderr)
print("\n".join(bad) or "ALL PASSED")
sys.exit(bool(bad))

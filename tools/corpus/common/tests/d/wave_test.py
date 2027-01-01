#!/usr/bin/env python3
"""Test of wave.py in a temporary git repository: not-ready refusal, merge + commit + sibling scan + sample + progress line,
the second wave with a case given back, and --no-commit.

Usage:  python tools/corpus/common/tests/d/wave_test.py      (Python 3.9+; removes its temporary folder at the end)
Prints one line per check and `ALL PASSED`, or stops at the first failing check with exit 1.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
R = Path(tempfile.mkdtemp(prefix="wave-test-"))
W = R / ".corpus-work" / "t"


def sh(*cmd):
    return subprocess.run(list(cmd), capture_output=True, text=True, cwd=R)


def drv(*args):
    p = sh(sys.executable, str(COMMON / "driver.py"), "--fs", "t", "--work", str(W), *args)
    if p.returncode:
        sys.exit(f"FAIL: driver {' '.join(args)}\n{p.stdout}\n{p.stderr}")
    return p


def wave(*extra):
    return sh(sys.executable, str(COMMON / "wave.py"), "--fs", "t", "--step", "s", "--into", "catalog/t/cases.jsonl", *extra)


def check(cond, what):
    if not cond:
        sys.exit(f"FAIL: {what}")
    print(f"ok  {what}")


def rec(i):
    return {"id": i, "class": "VAL", "area": i.split("-")[2], "scenario": "text of " + i, "mistake": "A reader shows another name for " + i,
        "build": [{"by": "writer", "writer": "w", "era": "latest", "options": [], "how": "run w"}],
        "expected": {"result": "reads-as-valid", "basis": "defined"}, "pointers": ["w manual"]}


def produce(unit, area, ids):
    drv("add", "--kind", "produce", "--step", "s", "--area", area, "--unit", unit)
    drv("next")
    drv("start", f"s/{unit}")
    (W / "s" / unit / "out.jsonl").write_text("".join(json.dumps(rec(i)) + "\n" for i in ids), encoding="utf-8")
    (W / "s" / unit / "gaps.tsv").write_text("id\tfield\tnote\n" + "".join(f"{i}\treaders\tnone run yet\n" for i in ids), encoding="utf-8")
    (W / "s" / unit / "log.md").write_text(f"RECORDS {len(ids)}\n", encoding="utf-8")


for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["config", "commit.gpgsign", "false"]):
    sh("git", *c)
(R / "catalog" / "t").mkdir(parents=True)
(R / "catalog" / "t" / "sources.json").write_text('{"sources": []}', encoding="utf-8")
(R / "catalog" / "t" / "cases.jsonl").write_text("", encoding="utf-8")
sh("git", "add", "-A")
sh("git", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "base")
W.mkdir(parents=True)
(W / "run-plan.json").write_text(json.dumps({"trailer": "Co-Authored-By: A <a@b>", "steps": {"s": {"gates": [], "review": "sample"}}}), encoding="utf-8")
drv("init")

produce("a1", "a", ["T-VAL-A-001", "T-VAL-A-002"])
p = wave("--message", "first", "--no-commit")
check(p.returncode == 1 and p.stdout.startswith("wave s: not ready:") and "s/a1" in p.stdout, "an open unit: `not ready`, exit 1")
drv("done", "s/a1")
produce("b1", "b", ["T-VAL-B-001"])
drv("done", "s/b1")
drv("next")
p = wave("--message", "first wave")
check(p.returncode == 0 and len(p.stdout.strip().splitlines()) == 1, f"one line printed: {p.stdout.strip()} {p.stderr[-300:]}")
check("s wave 1: merged 2 unit(s), 3 record(s), commit " in p.stdout and "sampled 2" in p.stdout and "next: s done=" in p.stdout,
      "the line has units, records, commit, sibling hits, sampled and the status line")
check(sh("git", "log", "-1", "--format=%(trailers)").stdout.strip() == "Co-Authored-By: A <a@b>", "the commit ends with the run plan's trailer")
check(sh("git", "log", "-1", "--format=%s").stdout.strip() == "t s wave 1: first wave"
      and len(json.loads((R / "catalog/t/cases.jsonl").read_text().splitlines()[0])) > 0, "the wave committed the catalog with its message")
w = json.loads((W / "s" / "waves.json").read_text())
check(w[0]["wave"] == 1 and w[0]["commit"] == sh("git", "rev-parse", "HEAD").stdout.strip() and w[0]["sampled"] == 2 and w[0]["records"] == 3,
      "waves.json records the wave")
check((W / "s" / "wave-1.log").is_file() and (W / "s" / "wave-1.siblings.txt").is_file()
      and (W / "PROGRESS.md").read_text().strip() == p.stdout.strip(), "log, siblings file and PROGRESS.md line written")
check((W / "s" / "a1" / "MERGED").is_file()
      and sum(1 for u in json.loads((W / "driver/state.json").read_text())["units"].values() if u["kind"] == "re-review") == 2,
      "the sample queued a re-review per area")
p = wave("--message", "again")
check(p.returncode == 1 and "not ready" in p.stdout, "the sample's re-reviews are open units: the next wave is not ready")
for u in json.loads((W / "driver/state.json").read_text())["units"].values():
    if u["kind"] == "re-review":
        drv("next")
        drv("start", u["id"])
        drv("done", u["id"])
produce("a2", "a", ["T-VAL-A-003"])
(W / "s" / "a2" / "back.tsv").write_text("key\tstate\tclass\tform\tmistake\tpointer\treason\told\tinto\n"
                                         "the second\tcannot-build\tVAL\ttext\t\tw manual\tw never writes it\tT-VAL-A-002\t\n", encoding="utf-8")
drv("done", "s/a2")
drv("next")
p = wave("--message", "second", "--no-commit")
check(p.returncode == 0 and "wave 2: merged 1 unit(s), 1 record(s), commit none" in p.stdout
      and json.loads((W / "s" / "waves.json").read_text())[1]["commit"] is None
      and sh("git", "log", "-1", "--format=%s").stdout.strip() == "t s wave 1: first wave", f"--no-commit: merged, nothing committed: {p.stdout} {p.stderr[-300:]}")
check([json.loads(x)["id"] for x in (R / "catalog/t/cases.jsonl").read_text().splitlines()] == ["T-VAL-A-001", "T-VAL-A-003", "T-VAL-B-001"]
      and "the second\tcannot-build\t" in (R / "catalog/t/candidates.tsv").read_text(), "a case that a unit gave back is a candidate again")
shutil.rmtree(R, ignore_errors=True)
print("ALL PASSED")

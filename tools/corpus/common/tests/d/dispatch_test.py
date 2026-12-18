#!/usr/bin/env python3
"""Test of dispatch.py with a fake worker, in a temporary git repository: units run, done, wave closed with turns per unit;
a worker that writes no DONE fails its unit and stops the handing out.

Usage:  python tools/corpus/common/tests/d/dispatch_test.py      (Python 3.9+; removes its temporary folder at the end)
Prints one line per check and `ALL PASSED`, or stops at the first failing check with exit 1.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
R = Path(tempfile.mkdtemp(prefix="dispatch-test-"))
W = R / ".corpus-work" / "t"
FAKE = R / "fake_worker.py"
FAKE.write_text('''import json, sys
from pathlib import Path
prompt, folder = Path(sys.argv[1]).read_text(encoding="utf-8"), Path(sys.argv[2])
unit = folder.name
if "bad" in unit:
    sys.exit(0)                                   # exits cleanly but writes no DONE: the unit fails
ids = {"a1": ["T-A-001", "T-A-002"], "a2": ["T-A-003"]}.get(unit, ["T-B-001"])
(folder / "out.jsonl").write_text("".join(json.dumps({"id": i, "scenario": "s " + i}) + "\\n" for i in ids), encoding="utf-8")
(folder / "log.md").write_text(f"RECORDS {len(ids)}\\n", encoding="utf-8")
(folder / "DONE").write_text("", encoding="utf-8")
print(json.dumps({"session_id": "fake-" + unit, "num_turns": {"a1": 10, "a2": 12}.get(unit, 40)}))
''', encoding="utf-8")


def sh(*cmd):
    return subprocess.run(list(cmd), capture_output=True, text=True, cwd=R)


def drv(*args):
    p = sh(sys.executable, str(COMMON / "driver.py"), "--fs", "t", "--work", str(W), *args)
    if p.returncode:
        sys.exit(f"FAIL: driver {' '.join(args)}\n{p.stdout}\n{p.stderr}")
    return p


def dispatch(*extra):
    return sh(sys.executable, str(COMMON / "dispatch.py"), "--fs", "t", "--runner", "command", "--poll", "0.2",
              "--command", f'"{sys.executable}" "{FAKE}" {{prompt_file}} {{folder}}', *extra)


def check(cond, what):
    if not cond:
        sys.exit(f"FAIL: {what}")
    print(f"ok  {what}")


try:
    for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["config", "commit.gpgsign", "false"]):
        sh("git", *c)
    (R / "catalog" / "t").mkdir(parents=True)
    (R / "catalog" / "t" / "sources.json").write_text('{"sources": []}', encoding="utf-8")
    (R / "catalog" / "t" / "cases.jsonl").write_text("", encoding="utf-8")
    sh("git", "add", "-A")
    sh("git", "commit", "-q", "-m", "base")
    W.mkdir(parents=True)
    (W / "run-plan.json").write_text(json.dumps({"concurrency": 2, "steps": {"s": {"gates": [], "review": "sample"}}}),
                                     encoding="utf-8")
    drv("init")
    for unit, area in (("a1", "a"), ("a2", "a"), ("b1", "b")):
        drv("add", "--kind", "produce", "--step", "s", "--area", area, "--unit", unit, "--model", "sonnet")

    p = dispatch("--wave", "--step s --into catalog/t/cases.jsonl --message first")
    check(p.returncode == 0, f"three units run and the wave closes: {p.stdout.strip()}")
    check(p.stdout.startswith("dispatch: 3 done, 0 failed;") and "turns median 12, over 1.5x 1 (b1)" in p.stdout,
          "one line with done count and the units over 1.5x the median turns")
    rj = json.loads((W / "s" / "a1" / "run.json").read_text(encoding="utf-8"))
    check(rj["turns"] == 10 and rj["session_id"] == "fake-a1", "run.json records the session and its turns")
    check("a1" in (W / "s" / "a1" / "prompt.txt").read_text(encoding="utf-8"), "the prompt names the unit")
    check(len((R / "catalog" / "t" / "cases.jsonl").read_text(encoding="utf-8").splitlines()) == 4, "the wave merged 4 records")

    drv("add", "--kind", "produce", "--step", "s", "--area", "a", "--unit", "bad1", "--model", "sonnet")
    p = dispatch()
    check(p.returncode == 1 and "1 failed" in p.stdout and "stopped" in p.stdout, f"a unit with no DONE stops it: {p.stdout.strip()}")
    st = drv("status", "--short").stdout
    check("failed: s/bad1" in st, "the driver records the failure")
    print("ALL PASSED")
finally:
    shutil.rmtree(R, ignore_errors=True)

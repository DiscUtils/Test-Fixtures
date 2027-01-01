#!/usr/bin/env python3
"""Test of triage.py on a hand-built driver state: a failed gate, a worker unit that hit a usage limit, a refused fix scope, a
question; the file has a section each with its `next:` line, and the one printed line is exact. A state with nothing failed prints
`triage: nothing failed`; a missing state exits 2.

Usage:  python tools/corpus/common/tests/d/triage_test.py      (Python 3.9+; removes its temporary folder at the end)
Prints one line per check and `ALL PASSED`, or stops at the first failing check with exit 1.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TRIAGE = Path(__file__).resolve().parents[2] / "triage.py"
R = Path(tempfile.mkdtemp(prefix="triage-test-"))
W = R / "work"


def run(*extra, work=W):
    return subprocess.run([sys.executable, str(TRIAGE), "--fs", "t", "--work", str(work), *extra], capture_output=True, text=True)


def check(cond, what):
    if not cond:
        sys.exit(f"FAIL: {what}")
    print(f"ok  {what}")


def unit(uid, kind, status, **kw):
    step, name = uid.split("/")
    return dict(id=uid, kind=kind, step=step, area="a", unit=name, status=status, deps=[], created=1, started=1, ended=2,
                model="sonnet", **kw)


try:
    cmd = "python lint.py x/out.jsonl"
    gate_folder = W / "s" / "a1.gate-produce"
    gate_folder.mkdir(parents=True)
    (gate_folder / "gates.log").write_text(f"$ {cmd}\nexit 1\n" + "".join(f"noise {i}\n" for i in range(20)) + "BAD RECORD T-VAL-A-002\n",
                                           encoding="utf-8")
    w1 = W / "s" / "b1"
    w1.mkdir(parents=True)
    (w1 / "run.json").write_text(json.dumps(dict(exit=1, turns=7, status="error")), encoding="utf-8")
    (w1 / "log.md").write_text("one\n\ntwo\nthree\nfour\n", encoding="utf-8")
    (w1 / "run.out").write_text(json.dumps(dict(type="result", result="You have hit your usage limit " + "x" * 700)), encoding="utf-8")
    w2 = W / "s" / "c1"
    w2.mkdir(parents=True)
    (w2 / "fix-scope.log").write_text("outside the list: T-VAL-A-009\n", encoding="utf-8")
    units = {u["id"]: u for u in (
        unit("s/a1.gate-produce", "gate", "failed", then="review", out="x/out.jsonl", gates=[dict(cmd=cmd, rc=1, s=0.1)]),
        unit("s/b1", "produce", "failed", reason="exit 1, no DONE, error"),
        unit("s/c1", "fix", "failed", reason="changes outside the fix list (check-fix-scope.py)"),
        unit("s/d1", "produce", "done"))}
    (W / "driver").mkdir()
    state = dict(fs="t", units=units, questions=[dict(id=1, unit="s/b1", text="which form?")], open=[], finished=[])
    (W / "driver" / "state.json").write_text(json.dumps(state), encoding="utf-8")

    p = run()
    out = (W / "triage.md").read_text(encoding="utf-8")
    check(p.returncode == 0 and p.stdout.strip() == f"triage: 3 failure(s), 1 question(s): {(W / 'triage.md').as_posix()}",
          f"one line printed: {p.stdout.strip()}")
    check("## s/a1.gate-produce" in out and f"failing gate command (exit 1): {cmd}" in out and "BAD RECORD T-VAL-A-002" in out
          and "noise 12" not in out and "noise 13" in out, "the gate section has the command and the last 8 output lines")
    check("retry-gate s/a1.gate-produce" in out, "the gate's next line is retry-gate")
    check("## s/b1" in out and "exit 1, turns 7, stop reason error" in out and "  two\n  three\n  four\n" in out and "  one" not in out
          and "worker result: You have hit your usage limit" in out and "x" * 571 not in out and "x" * 570 in out, "the worker section has run.json, log.md and the result (600 chars)")
    check("requeue s/b1\n" in out, "a usage limit is requeued as it is")
    check("## s/c1" in out and "T-VAL-A-009" in out and "requeue s/c1 --brief .claude/skills/corpus-unit/kinds/fix.md\n" in out,
          "a refused fix scope names the IDs and requeues with the repair brief")
    check("s/d1" not in out and "Q1 (s/b1): which form?" in out, "done units are left out and the question has a line")
    check(max(len(l) for l in out.splitlines() if not l.startswith("worker result")) <= 400, "lines stay short")

    p = run("--out", str(R / "o.md"))
    check(p.returncode == 0 and (R / "o.md").is_file() and str(R / "o.md").replace("\\", "/") in p.stdout, "--out writes elsewhere")
    for u in units.values():
        u["status"] = "done"
    state["questions"] = []
    (W / "driver" / "state.json").write_text(json.dumps(state), encoding="utf-8")
    p = run()
    check(p.returncode == 0 and p.stdout.strip() == "triage: nothing failed", "nothing failed prints one line")
    p = run(work=R / "nowhere")
    check(p.returncode == 2, "no state is bad input (exit 2)")
    print("ALL PASSED")
finally:
    shutil.rmtree(R, ignore_errors=True)

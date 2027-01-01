#!/usr/bin/env python3
"""Test of dispatch.py with a fake worker, in a temporary git repository: units run, done, wave closed with turns per unit;
a worker that writes no DONE fails its unit and stops the handing out; --step-loop runs the waves of a whole step (a sampled\nre-review queued by wave 1 runs, then wave 2 closes); a unit with no brief falls back to the shipped kind file; the prompt starts with the skill line.

Usage:  python tools/corpus/common/tests/d/dispatch_test.py      (Python 3.9+; removes its temporary folder at the end)
Prints one line per check and `ALL PASSED`, or stops at the first failing check with exit 1.
"""
import os
import json
import re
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
if "noout" in unit:
    (folder / "DONE").write_text("", encoding="utf-8")   # a unit of an `"output": "none"` step writes no out.jsonl
    sys.exit(0)
ids = {"a1": ["T-VAL-A-001", "T-VAL-A-002"], "a2": ["T-VAL-A-003"]}.get(unit, ["T-VAL-B-001"])
rec = lambda i: {"id": i, "class": "VAL", "area": i.split("-")[2], "scenario": "text of " + i, "mistake": "A reader shows another name for " + i,
        "build": [{"by": "writer", "writer": "w", "era": "latest", "options": [], "how": "run w"}],
        "expected": {"result": "reads-as-valid", "basis": "defined"}, "pointers": ["w manual"]}
(folder / "out.jsonl").write_text("".join(json.dumps(rec(i)) + "\\n" for i in ids), encoding="utf-8")
(folder / "gaps.tsv").write_text("id\\tfield\\tnote\\n" + "".join(f"{i}\\treaders\\tnone run yet\\n" for i in ids), encoding="utf-8")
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
    (W / "briefs").mkdir()
    (W / "briefs" / "s-produce.md").write_text("default brief", encoding="utf-8")
    (W / "briefs" / "s-re-review.md").write_text("default re-review brief", encoding="utf-8")
    for unit, area in (("a1", "a"), ("a2", "a"), ("b1", "b")):
        drv("add", "--kind", "produce", "--step", "s", "--area", area, "--unit", unit, "--model", "sonnet")

    os.environ["CORPUS_RECLAIM_AFTER"] = "0"
    p = dispatch()
    check(p.returncode == 1 and "run-facts.md is missing" in p.stdout and "corpus-unit/SKILL.md" in p.stdout and not (W / "s" / "a1" / "prompt.txt").exists(),
          f"a worker unit is not started without <work>/run-facts.md: {p.stdout.strip()}")
    (W / "run-facts.md").write_text("facts", encoding="utf-8")
    p = dispatch("--wave", "--step s --into catalog/t/cases.jsonl --message first")
    del os.environ["CORPUS_RECLAIM_AFTER"]
    check(p.returncode == 0, f"three units run and the wave closes: {p.stdout.strip()}")
    check(p.stdout.startswith("dispatch: 3 done, 0 failed;") and "turns median 12, over 1.5x 1 (b1)" in p.stdout,
          "one line with done count and the units over 1.5x the median turns")
    rj = json.loads((W / "s" / "a1" / "run.json").read_text(encoding="utf-8"))
    check(rj["turns"] == 10 and rj["session_id"] == "fake-a1", "run.json records the session and its turns")
    pt = (W / "s" / "a1" / "prompt.txt").read_text(encoding="utf-8")
    check("a1" in pt and "s-produce.md" in pt, "the prompt names the unit and the default brief")
    check(len((R / "catalog" / "t" / "cases.jsonl").read_text(encoding="utf-8").splitlines()) == 4, "the wave merged 4 records")

    check("If the Skill tool is unavailable, Read `.claude/skills/corpus-unit/SKILL.md` instead." in pt, "the prompt names the SKILL.md fallback")
    drv("add", "--kind", "produce", "--step", "s", "--area", "j", "--unit", "j1", "--model", "sonnet", "--agent", "corpus-judge")
    p = dispatch()
    pj = (W / "s" / "j1" / "prompt.txt").read_text(encoding="utf-8")
    check("Invoke the corpus-unit skill" not in pj and "Skill tool" not in pj and pj.startswith("Read your brief"), f"a corpus-judge prompt has no skill line: {pj.splitlines()[0]}")
    drv("add", "--kind", "produce", "--step", "s", "--area", "d", "--unit", "d1", "--model", "sonnet")
    drv("next")                         # handed out, never started: a dispatch that died
    p = dispatch()
    check(not (W / "s" / "d1" / "DONE").exists(), f"a unit handed out just now is left to its dispatcher: {p.stdout.strip()}")
    os.environ["CORPUS_RECLAIM_AFTER"] = "0"     # the earlier dispatcher is long gone
    p = dispatch()
    del os.environ["CORPUS_RECLAIM_AFTER"]
    check("s/d1" not in drv("status", "--short").stdout.split("failed:")[-1] and (W / "s" / "d1" / "DONE").exists(),
          f"a new dispatch reclaims a unit an earlier run was handed and never started: {p.stdout.strip()}")
    drv("add", "--kind", "produce", "--step", "s", "--area", "a", "--unit", "bad1", "--model", "sonnet")
    p = dispatch()
    check(p.returncode == 1 and "1 failed" in p.stdout and "stopped" in p.stdout, f"a unit with no DONE stops it: {p.stdout.strip()}")
    st = drv("status", "--short").stdout
    check("failed: s/bad1" in st, "the driver records the failure")
    check("; triage: 1 failure(s), 0 question(s): " in p.stdout and "s/bad1" in (W / "triage.md").read_text(encoding="utf-8"),
          "the stopped line carries triage.py's line and triage.md names the unit")
    (W / "briefs" / "s-produce.md").unlink()
    drv("add", "--kind", "produce", "--step", "s", "--area", "c", "--unit", "c0", "--model", "sonnet")
    p = dispatch()
    check(p.returncode == 1 and not (W / "s" / "c0" / "prompt.txt").exists() and "s/c0" in drv("status", "--short").stdout,
          f"a unit with no brief and no default brief fails and is not run: {p.stdout.strip()}")
    # --step-loop in a second filesystem "u": wave 1 samples re-reviews (whole), the loop runs them and closes wave 2
    check("Invoke the corpus-unit skill first, then read your brief" in pt, "the prompt starts with the corpus-unit skill line")
    W2 = R / ".corpus-work" / "u"
    (R / "catalog" / "u").mkdir(parents=True)
    (R / "catalog" / "u" / "sources.json").write_text('{"sources": []}', encoding="utf-8")
    (R / "catalog" / "u" / "cases.jsonl").write_text("", encoding="utf-8")
    sh("git", "add", "-A")
    sh("git", "commit", "-q", "-m", "base u")
    W2.mkdir(parents=True)
    (W2 / "run-facts.md").write_text("facts", encoding="utf-8")
    (W2 / "run-plan.json").write_text(json.dumps({"concurrency": 2, "steps": {"s": {"gates": [], "review": "sample"}}}),
                                      encoding="utf-8")
    (W2 / "briefs").mkdir()
    (W2 / "briefs" / "own.md").write_text("own brief", encoding="utf-8")
    kinds = R / ".claude" / "skills" / "corpus-unit" / "kinds"
    kinds.mkdir(parents=True)
    (kinds / "review.md").write_text("generic review kind file", encoding="utf-8")
    sh(sys.executable, str(COMMON / "driver.py"), "--fs", "u", "--work", str(W2), "init")
    for unit, area in (("a1", "a"), ("a2", "a")):
        sh(sys.executable, str(COMMON / "driver.py"), "--fs", "u", "--work", str(W2), "add", "--kind", "produce", "--step", "s",
           "--area", area, "--unit", unit, "--model", "sonnet", "--brief", str(W2 / "briefs" / "own.md"))
    p = sh(sys.executable, str(COMMON / "dispatch.py"), "--fs", "u", "--runner", "command", "--poll", "0.2", "--command",
           f'"{sys.executable}" "{FAKE}" {{prompt_file}} {{folder}}', "--wave", "--step s --into catalog/u/cases.jsonl --message loop",
           "--step-loop")
    check(p.returncode == 0 and p.stdout.startswith("dispatch: 4 done, 0 failed, 2 wave(s);"),
          f"--step-loop runs the sampled re-review and closes a second wave: {p.stdout.strip()} {p.stderr.strip()}")
    pw = (W2 / "PROGRESS.md").read_text(encoding="utf-8")
    check("s wave 1:" in pw and "s wave 2:" in pw, "each wave appends its own PROGRESS.md line")
    rr = next((W2 / "s").glob("*.re-review*/prompt.txt")).read_text(encoding="utf-8")
    check(rr.startswith("Invoke the corpus-unit skill first") and "kinds/review.md" in rr.replace("\\", "/"),
          "a re-review with no brief gets the shipped kind file")
    # units that stay open end the run with a stop reason, before wave.py runs
    d2 = lambda *a: sh(sys.executable, str(COMMON / "driver.py"), "--fs", "u", "--work", str(W2), *a)
    d2("add", "--kind", "produce", "--step", "s", "--area", "z", "--unit", "z1", "--model", "sonnet", "--brief", str(W2 / "briefs" / "own.md"))
    wv = ["--wave", "--step s --into catalog/u/cases.jsonl --message more", "--step-loop"]
    disp = lambda: sh(sys.executable, str(COMMON / "dispatch.py"), "--fs", "u", "--runner", "command", "--poll", "0.2", "--command",
                      f'"{sys.executable}" "{FAKE}" {{prompt_file}} {{folder}}', *wv)
    d2("replan", "--concurrency", "0")
    p = disp()
    check(p.returncode == 1 and "stopped: blocked by pause" in p.stdout and "wave.py failed" not in p.stdout, f"concurrency 0: {p.stdout.strip()}")
    plan2 = json.loads((W2 / "run-plan.json").read_text(encoding="utf-8"))
    plan2["steps"]["s"]["units"] = 1
    (W2 / "run-plan.json").write_text(json.dumps(plan2), encoding="utf-8")
    d2("replan", "--concurrency", "2")
    p = disp()
    check(p.returncode == 1 and "stopped: blocked by budget" in p.stdout and "wave.py failed" not in p.stdout, f"a spent step budget: {p.stdout.strip()}")
    wv = []
    p = disp()
    check(p.returncode == 1 and "stopped: blocked by budget" in p.stdout and "at budget: s (1 waiting)" in p.stdout,
          f"a spent step budget without --wave: {p.returncode} {p.stdout.strip()}")
    p = sh(sys.executable, str(COMMON / "dispatch.py"), "--fs", "u", "--step-loop")
    check(p.returncode == 2, "--step-loop without --wave is refused")
    # a failed packet build does not run the unit; a step with "output": "none" completes with no out.jsonl
    W3 = R / ".corpus-work" / "v"
    (R / "catalog" / "v").mkdir(parents=True)
    (R / "catalog" / "v" / "sources.json").write_text('{"sources": []}', encoding="utf-8")
    W3.mkdir(parents=True)
    (W3 / "run-facts.md").write_text("facts", encoding="utf-8")
    (W3 / "briefs").mkdir()
    (W3 / "briefs" / "own.md").write_text("own brief", encoding="utf-8")
    gate = f'"{sys.executable}" -c "import sys; sys.exit(0)"'
    (W3 / "run-plan.json").write_text(json.dumps({"concurrency": 2, "steps": {
        "p": {"gates": [], "review": "sample", "packet": {"rules": [], "traces": False}},
        "w": {"gates": [gate], "output": "none"}}}), encoding="utf-8")
    d3 = lambda *a: sh(sys.executable, str(COMMON / "driver.py"), "--fs", "v", "--work", str(W3), *a)
    d3("init")
    (W3 / "recs.jsonl").write_text(json.dumps({"id": "V-1", "anchors": ["nolist|k|1"]}) + "\n", encoding="utf-8")
    d3("add", "--kind", "produce", "--step", "p", "--area", "a", "--unit", "pk1", "--model", "sonnet",
       "--brief", str(W3 / "briefs" / "own.md"), "--records", str(W3 / "recs.jsonl"))
    disp3 = lambda: sh(sys.executable, str(COMMON / "dispatch.py"), "--fs", "v", "--runner", "command", "--poll", "0.2", "--command",
                       f'"{sys.executable}" "{FAKE}" {{prompt_file}} {{folder}}')
    p = disp3()
    tri = (W3 / "triage.md").read_text(encoding="utf-8") if (W3 / "triage.md").is_file() else ""
    check(p.returncode == 1 and "1 failed" in p.stdout and not (W3 / "p" / "pk1" / "prompt.txt").exists() and "failed: p/pk1" in d3("status", "--short").stdout,
          f"a unit whose packet build failed is failed and not run: {p.stdout.strip()}")
    check("packet error: " in tri and "lists" in tri and "requeue p/pk1" in tri, f"triage.md names the packet error and its list: {tri}")
    d3("add", "--kind", "produce", "--step", "w", "--area", "a", "--unit", "noout1", "--model", "sonnet", "--brief", str(W3 / "briefs" / "own.md"))
    d3("dismiss", "p/pk1", "--by", "w/noout1")
    p = disp3()
    st = d3("status", "--short").stdout
    check(p.returncode == 0 and "1 done" in p.stdout and not (W3 / "w" / "noout1" / "out.jsonl").exists() and "failed: w" not in st,
          f"an output-none unit completes with no out.jsonl: {p.stdout.strip()} {p.stderr.strip()}")
    d3("add", "--kind", "xref", "--step", "w", "--area", "a", "--unit", "noout-xr1", "--ref", "ref:a/thing", "--model", "sonnet",
       "--brief", str(W3 / "briefs" / "own.md"))   # writes DONE but no resolved.tsv: its done is refused
    p = disp3()
    st = d3("status", "--short").stdout
    check(p.returncode == 1 and "refused" in p.stdout and "w/noout-xr1" in st.split("failed:", 1)[-1],
          f"a unit whose done is refused is failed, not left running: {p.stdout.strip()} | {st.strip()}")
    d3("dismiss", "w/noout-xr1", "--by", "w/noout1")
    envfake = W3 / "envfake.py"        # the fake worker, plus the model variables it was given
    envfake.write_text("import os, pathlib, runpy, sys\n"
                       "pathlib.Path(sys.argv[2], 'env.txt').write_text(' '.join(os.environ.get(f'ANTHROPIC_DEFAULT_{m}_MODEL', '-') "
                       "for m in ('SONNET', 'OPUS')))\n"
                       "sys.argv = sys.argv[3:4] + sys.argv[1:3]\nrunpy.run_path(sys.argv[0], run_name='__main__')\n", encoding="utf-8")
    d3("add", "--kind", "produce", "--step", "w", "--area", "a", "--unit", "env1", "--model", "sonnet", "--brief", str(W3 / "briefs" / "own.md"))
    p = sh(sys.executable, str(COMMON / "dispatch.py"), "--fs", "v", "--runner", "command", "--poll", "0.2", "--command",
           f'"{sys.executable}" "{envfake.as_posix()}" {{prompt_file}} {{folder}} "{Path(FAKE).as_posix()}"')
    envf = W3 / "w" / "env1" / "env.txt"
    got = envf.read_text(encoding="utf-8").split() if envf.is_file() else []
    check(p.returncode == 0 and len(got) == 2 and all(re.search(r"-\d+-\d+$", g) for g in got),
          f"a worker gets the pinned model versions: {got} {p.stdout.strip()} {p.stderr.strip()}")
    print("ALL PASSED")
finally:
    shutil.rmtree(R, ignore_errors=True)

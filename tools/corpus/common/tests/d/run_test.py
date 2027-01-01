#!/usr/bin/env python3
"""Simulated run of driver.py: pipeline with per-step gates and review batches, locks, budgets, xref gating, settle and fix scope,
disputes into a dispute unit, retry-gate, script units, auto-reap, unit-time concurrency suggestion.

Usage:  python tools/corpus/common/tests/d/run_test.py      (Python 3.9+; works in a temporary folder, removes it at the end)
Prints one line per check and `ALL PASSED`, or stops at the first failing check with exit 1.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRIVER = HERE.parents[1] / "driver.py"
GATE = HERE / "gate_ok.py"
W = Path(tempfile.mkdtemp(prefix="driver-test-"))


def drv(*args, ok=True):
    p = subprocess.run([sys.executable, str(DRIVER), "--fs", "t", "--work", str(W), *args], capture_output=True, text=True, cwd=W)
    if ok is not None and (p.returncode == 0) != ok:
        sys.exit(f"FAIL: driver {' '.join(args)} -> {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p


def check(cond, what):
    if not cond:
        sys.exit(f"FAIL: {what}")
    print(f"ok  {what}")


def nxt():
    return [json.loads(l) for l in drv("next").stdout.splitlines() if l.strip()]


def write(uid, recs):
    (W / uid / "out.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")


def state():
    return json.loads((W / "driver" / "state.json").read_text(encoding="utf-8"))


def units():
    return state()["units"]


def run_through(uid):
    drv("start", uid)
    drv("done", uid)


gate = f'"{sys.executable}" "{GATE}" {{out}}'
GO = W / "go"     # the slow gate waits for this file (at most 2 minutes), so the lock check does not race the clock
slow = f'"{sys.executable}" -c "import os, time; [time.sleep(0.1) for _ in range(1200) if not os.path.exists(r\'{GO}\')]"'
plan = {"concurrency": 4, "steps": {"research": {"units": 7, "gates": [gate], "review_batches": 2},
                                    "fix": {"gates": [gate]}, "slow": {"gates": [slow]}}}
(W / "catalog" / "t").mkdir(parents=True)                 # the driver runs from the repository root; packets read sources.json
(W / "catalog" / "t" / "sources.json").write_text('{"sources": []}', encoding="utf-8")
check("no run plan" in drv("init", ok=False).stderr, "init refuses without <work>/run-plan.json")
(W / "run-plan.json").write_text(json.dumps(plan), encoding="utf-8")
(W / "catalog" / "t" / "cases.jsonl").write_text('{"id": "T-VAL-DIR-001", "area": "dir"}\n', encoding="utf-8")   # `dir` has IDs, `xattr` none
drv("init")
check("has no `gates`" in drv("add", "--kind", "produce", "--step", "other", "--area", "a", "--unit", "a", ok=False).stderr,
      "a produce unit of a step without gates in the run plan is refused")

# --- produce two outputs; locks; xref
drv("add", "--kind", "produce", "--step", "research", "--area", "alloc", "--unit", "alloc")
drv("add", "--kind", "produce", "--step", "research", "--area", "dir", "--unit", "dir")
check([u["id"] for u in nxt()] == ["research/alloc", "research/dir"], "next hands out both produce units")
drv("start", "research/alloc")
check("folder has a writer" in drv("start", "research/alloc", ok=False).stderr, "a second writer is refused by the folder lock")
drv("start", "research/dir")
write("research/alloc", [{"id": "T-VAL-ALLOC-001", "scenario": "a", "requires": [{"case": "ref:dir/htree leaf block"}, {"case": "ref:xattr/big value, inline"}]},
                         {"id": "T-VAL-ALLOC-002", "scenario": "b"}])
drv("done", "research/alloc")
check(not (W / "research/alloc/LOCK").exists(), "done releases the lock")
x = [u for u in units().values() if u["kind"] == "xref"]
check(len(x) == 1 and x[0]["area"] == "dir" and x[0]["ref"] == "ref:dir/htree leaf block", "a ref: placeholder became an xref unit")
check((W / "xref-held.tsv").read_text() == "ref:xattr/big value, inline\txattr\tresearch/alloc\n" and "held references: 1 (xattr 1)" in drv("status").stdout,
      "a reference into an area without records is held, not a unit")
check("not merge-ready" in drv("merge-ready", ok=False).stderr, "merge-ready refuses while the xref unit is open")

# --- per-step gate and review batches; pipelined settle
got = nxt()
check(units()["research/alloc.gate-produce"]["status"] == "done", "the step's gate ran on the produce output before review")
reviews = [u["id"] for u in got if u["kind"] == "review"]
check(reviews == ["research/alloc.review-1", "research/alloc.review-2"], "review_batches of the step: two review units")
check(len(got) <= 3, "next respects the concurrency (4, one running)")
xl = [u for u in got if u["kind"] == "xref"]
check(not xl or (xl[0].get("from_unit") == "research/alloc" and xl[0]["step"] == "xref"), "an xref line carries from_unit and step")
r1 = next(u for u in got if u["id"] == "research/alloc.review-1")
check([json.loads(l)["id"] for l in Path(r1["batch_records"]).read_text().splitlines()] == ["T-VAL-ALLOC-001"]
      and r1["packets"] == [str(W / "research" / "alloc.review-1" / "packet-1.md")] and "## T-VAL-ALLOC-001" in
      Path(r1["packets"][0]).read_text() and "## T-VAL-ALLOC-002" in (W / "research" / "alloc.review-2" / "packet-1.md").read_text()
      and "packets_error" not in r1, "the driver splits the output into the review batches and writes each batch's packets")
for r in reviews:
    drv("start", r)
drv("done", reviews[0])
check("research/alloc.settle" not in units(), "settle waits for all of its output's reviews")
check("belongs to a re-review" in drv("done", reviews[1], "--disputes-file", __file__, ok=False).stderr,
      "--disputes-file is taken only from a re-review")
drv("done", reviews[1])
got = nxt()
st = [u for u in got if u["id"] == "research/alloc.settle"]
check(st and "research/dir" not in [u["id"] for u in got], "alloc settle is ready while dir is still producing (pipelining)")
check(Path(st[0]["fix_list"]).read_text().split() == ["T-VAL-ALLOC-001", "T-VAL-ALLOC-002"] and Path(st[0]["before"]).is_file(),
      "the settle is given the output's records and their IDs")

# --- settle out of scope, then a good settle
drv("start", "research/alloc.settle")
write("research/alloc.settle", [{"id": "T-VAL-ALLOC-001", "scenario": "a"}])
check("outside the fix list" in drv("done", "research/alloc.settle", ok=False).stderr,
      "a settle that drops a record it was given fails check-fix-scope")
check(units()["research/alloc.settle"]["status"] == "failed", "the failed settle is kept in the queue")
before = W / "alloc-records.jsonl"
shutil.copyfile(W / "research/alloc/out.jsonl", before)
drv("add", "--kind", "settle", "--step", "research", "--area", "alloc", "--unit", "alloc.settle-2", "--before", str(before))
nxt()
drv("start", "research/alloc.settle-2")
write("research/alloc.settle-2", [{"id": "T-VAL-ALLOC-001", "scenario": "a2"}, {"id": "T-VAL-ALLOC-002", "scenario": "b"},
                                  {"id": "T-VAL-ALLOC-003", "scenario": "stub from review"}])
drv("done", "research/alloc.settle-2")
got = nxt()
check(units()["research/alloc.settle-2.gate-settle"]["status"] == "done", "the gate ran again after the settle")
rr = [u for u in got if u["kind"] == "re-review"]
check(rr and Path(rr[0]["changed"]).read_text().split() == ["T-VAL-ALLOC-001", "T-VAL-ALLOC-003"],
      "one re-review of the changed and added records only")

# --- disputes after the re-review -> dispute unit with set-open; no second settle
drv("start", rr[0]["id"])
(W / "disputes.tsv").write_text("T-VAL-ALLOC-001\tIs the stub a separate form?\n", encoding="utf-8")
drv("done", rr[0]["id"], "--disputes-file", str(W / "disputes.tsv"))
s = state()
check(s["open"] and s["open"][0]["ids"] == ["T-VAL-ALLOC-001"], "remaining disputes are recorded under `open`")
check(not any(u["kind"] == "settle" and u["status"] == "queued" for u in s["units"].values()), "no second settle")
dp = [u for u in nxt() if u["id"].endswith(".disputes")]
check(dp and "set-open.py" in dp[0]["run"], "a dispute unit is handed out with its set-open.py command")
drv("start", dp[0]["id"])
subprocess.run(dp[0]["run"], shell=True, check=True, capture_output=True)
rec = json.loads((W / dp[0]["id"] / "out.jsonl").read_text(encoding="utf-8").splitlines()[0])
check(rec["open"] == [{"question": "Is the stub a separate form?", "kind": "dispute", "unit": rr[0]["id"]}],
      "set-open appends the dispute as an open entry")
drv("done", dp[0]["id"])
check(any(f["output"] == "research/alloc.settle-2" for f in state()["finished"]), "the dispute unit ends the output")

# --- a dispute unit may only add open entries
drv("add", "--kind", "produce", "--step", "fix", "--area", "x", "--unit", "p")
nxt()
drv("start", "fix/p")
write("fix/p", [{"id": "T-VAL-X-001", "scenario": "x"}])
drv("done", "fix/p")
for u in nxt():
    run_through(u["id"])
for u in nxt():
    drv("start", u["id"])
    write(u["id"], [{"id": "T-VAL-X-001", "scenario": "x2"}])
    drv("done", u["id"])
rr = [u for u in nxt() if u["kind"] == "re-review"][0]
drv("start", rr["id"])
(W / "d2.tsv").write_text("T-VAL-X-001\tq\n", encoding="utf-8")
drv("done", rr["id"], "--disputes-file", str(W / "d2.tsv"))
dp = [u for u in nxt() if u["id"].endswith(".disputes")][0]
drv("start", dp["id"])
write(dp["id"], [{"id": "T-VAL-X-001", "scenario": "changed", "open": [{"question": "q", "kind": "dispute", "unit": "u"}]}])
check("outside the fix list" in drv("done", dp["id"], ok=False).stderr, "a dispute unit that changes more than `open` fails")

# --- gate failure stops the pipeline; retry-gate after the fix
write("research/dir", [{"id": "T-VAL-DIR-001", "scenario": "BAD"}])
drv("done", "research/dir")
nxt()
check(units()["research/dir.gate-produce"]["status"] == "failed", "a failing gate fails the gate unit")
check(not any(u.startswith("research/dir.review") for u in units()), "no review after a failed gate")
check("failed again" in drv("retry-gate", "research/dir", ok=False).stderr, "retry-gate on an unfixed output fails again")
write("research/dir", [{"id": "T-VAL-DIR-001", "scenario": "fixed"}])
drv("retry-gate", "research/dir")
check("research/dir.review-1" in units(), "retry-gate after the fix passes and the pipeline goes on, without a new unit")

# --- budget: research has 7 units; started so far: alloc, dir, 2 reviews, 2 settles, 1 re-review
drv("add", "--kind", "produce", "--step", "research", "--area", "inode", "--unit", "inode")
check(not any(u["id"] == "research/inode" for u in nxt()), "next hands out nothing past the step budget")
check("STOPPED at budget" in drv("status").stdout and "research/inode" in drv("status").stdout,
      "status reports the step stopped and what is left")
drv("budget", "--step", "research", "--units", "40")
check(any(u["id"] == "research/inode" for u in nxt()), "raising the budget releases the unit")

# --- xref unit needs resolved.tsv; merge-ready
xid = x[0]["id"]
drv("start", xid)
check("resolved.tsv" in drv("done", xid, ok=False).stderr, "an xref unit is not done without its resolved.tsv line")
(W / xid / "resolved.tsv").write_text("ref:dir/htree leaf block\tnone\n", encoding="utf-8")
check("not a record ID" in drv("done", xid, ok=False).stderr, "an xref resolved to `none` is refused (the worker fails the unit with a lead instead)")
(W / xid / "resolved.tsv").write_text("ref:dir/htree leaf block\tT-VAL-DIR-001\n", encoding="utf-8")
drv("done", xid)
check(drv("merge-ready").returncode == 0 and "research/inode" in drv("merge-ready", "--step", "research", ok=False).stderr,
      "merge-ready --step refuses while a unit of the step is open")
m = subprocess.run([sys.executable, str(DRIVER.parent / "merge.py"), "--fs", "t", "--work", str(W), "--into", str(W / "m.jsonl"),
                    str(W / "research" / "alloc")], capture_output=True, text=True, cwd=W)
check(m.returncode == 1 and "not merge-ready" in m.stderr and "research/inode" in m.stderr and not (W / "m.jsonl").exists(),
      "merge.py passes the units' step: a merge is refused while another unit of the step is open")
drv("fail", "research/inode", "--reason", "simulated")
check(drv("merge-ready").returncode == 0, "merge-ready once no xref unit is open")

# --- fix unit: record list only, scope checked
fl = W / "fix.txt"
before.write_text(json.dumps({"id": "A", "v": 1}) + "\n" + json.dumps({"id": "B", "v": 1}) + "\n", encoding="utf-8")
check("explicit list" in drv("add", "--kind", "fix", "--step", "fix", "--area", "a", "--unit", "fix-x", ok=False).stderr,
      "a fix unit without a record list is refused")
fl.write_text("A\tsince\n", encoding="utf-8")
drv("add", "--kind", "fix", "--step", "fix", "--area", "a", "--unit", "fix-0", "--fix-list", str(fl), "--before", str(before))
nxt()
drv("start", "fix/fix-0")
write("fix/fix-0", [{"id": "A", "v": 2}, {"id": "B", "v": 1}])
check("one record ID per line" in drv("done", "fix/fix-0", ok=False).stderr, "a claim-path fix list is refused (record IDs only)")
fl.write_text("A\n", encoding="utf-8")
drv("add", "--kind", "fix", "--step", "fix", "--area", "a", "--unit", "fix-1", "--fix-list", str(fl), "--before", str(before))
nxt()
drv("start", "fix/fix-1")
write("fix/fix-1", [{"id": "A", "v": 2}, {"id": "B", "v": 9}])
check("outside the fix list" in drv("done", "fix/fix-1", ok=False).stderr, "a change outside the fix list fails the fix unit")
drv("add", "--kind", "fix", "--step", "fix", "--area", "a", "--unit", "fix-2", "--fix-list", str(fl), "--before", str(before))
nxt()
proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
drv("start", "fix/fix-2", "--pid", str(proc.pid))
check([json.loads(l)["id"] for l in (W / "fix/fix-2/given.jsonl").read_text(encoding="utf-8").splitlines()] == ["A"],
      "a fix unit is given the listed records alone")
write("fix/fix-2", [{"id": "A", "v": 2}])
p = drv("done", "fix/fix-2")
time.sleep(1)
sys.path.insert(0, str(DRIVER.parent))
import driver  # noqa: E402
chain = [{"id": "A", "build": [{"by": "writer"}, {"by": "field-edit", "base": "B"}, {"by": "field-edit", "base": "fresh image"}]},
         {"id": "B", "build": [{"by": "field-edit", "base": "C"}]}, {"id": "C"}, {"id": "D"}]
check([json.loads(l)["id"] for l in driver.listed_and_bases("".join(json.dumps(r) + "\n" for r in chain), ["A"]).splitlines()] == ["A", "B", "C"],
      "the bases of every route go with a listed record, and nothing else")
check([driver.kind_file(k).name for k in ("re-review", "settle", "xref", "repair", "map")] == ["review.md", "review.md", "elaborate.md", "fix.md", "map.md"],
      "a unit kind without a file of its own has the file that says its work")
check("reaped" in p.stderr and proc.poll() is not None, "done kills the unit's recorded leftover process")
rr = [u for u in nxt() if u["id"] == "fix/fix-2.re-review"]
check(rr and Path(rr[0]["changed"]).read_text() == "A\n", "an in-scope fix goes to its gate and one re-review of A")

# --- script units: no gate, no review
drv("add", "--kind", "script", "--step", "anchors", "--area", "x", "--unit", "extract")
check(any(u["id"] == "anchors/extract" for u in nxt()), "a script unit is handed out")
run_through("anchors/extract")
check(not any(k.startswith("anchors/extract.") for k in units()), "a script unit gets no gate and no review")

# --- a gate's commands run with driver.lock released; a stale lock of a dead process is taken over
drv("add", "--kind", "produce", "--step", "slow", "--area", "s", "--unit", "s")
nxt()
drv("start", "slow/s")
write("slow/s", [{"id": "T-VAL-S-001", "scenario": "s"}])
drv("done", "slow/s")
bg = subprocess.Popen([sys.executable, str(DRIVER), "--fs", "t", "--work", str(W), "next"], cwd=W, stdout=subprocess.PIPE,
                      stderr=subprocess.PIPE, text=True)
for _ in range(600):
    if units()["slow/s.gate-produce"]["status"] == "running":
        break
    time.sleep(0.1)
drv("question", "slow/s", "asked while the gate sleeps")
drv("status")
check(bg.poll() is None and units()["slow/s.gate-produce"]["status"] == "running",
      "another driver call succeeds while a gate's command sleeps")
GO.touch()
bg.communicate(timeout=60)
s = state()
check(s["units"]["slow/s.gate-produce"]["status"] == "done" and any(x["text"] == "asked while the gate sleeps" for x in s["questions"]),
      "the gate's result and the other call's write are both kept")
mt = (W / "driver" / "state.json").stat().st_mtime_ns
drv("status")
drv("merge-ready", "--step", "anchors")
check((W / "driver" / "state.json").stat().st_mtime_ns == mt, "status and merge-ready do not rewrite state.json")
dead = subprocess.Popen([sys.executable, "-c", "pass"])
dead.wait()
(W / "driver" / "driver.lock").write_text(str(dead.pid), encoding="utf-8")
t0 = time.time()
drv("status")
check(time.time() - t0 < 10 and not (W / "driver" / "driver.lock").exists(), "a lock whose pid is dead is stale and taken over")

# --- a "sample" step: produce -> gate -> end, no review; sample, errors-file, rework, status --short
def make(step, unit, area, ids, tag="v1"):
    drv("add", "--kind", "produce", "--step", step, "--area", area, "--unit", unit, *(["--brief", str(W / "bp.md")] if step == "samp" else []))
    nxt()
    drv("start", f"{step}/{unit}")
    write(f"{step}/{unit}", [{"id": i, "scenario": tag} for i in ids])
    drv("done", f"{step}/{unit}")


p = json.loads((W / "run-plan.json").read_text(encoding="utf-8"))
p["steps"]["samp"] = {"gates": [gate], "review": "sample"}
(W / "run-plan.json").write_text(json.dumps(p), encoding="utf-8")
st = state()
st["plan"], st["concurrency"] = p, 50
(W / "driver" / "state.json").write_text(json.dumps(st), encoding="utf-8")
for i in range(1, 6):
    make("samp", f"x{i}", "x", [f"T-X{i}-{j:03d}" for j in range(1, 4)])
make("samp", "y1", "y", ["T-Y1-001", "T-Y1-002"])
make("samp", "none", "z", [])
make("slow", "none", "z", [])
nxt()
check(sum(f["why"] == "no records" for f in state()["finished"]) == 2 and not any(p["root_unit"] == "none" for p in state()["pool"])
      and not any(u.get("root_unit") == "none" and u["kind"] in ("review", "re-review", "settle", "fix") for u in units().values()),
      "an output with no records finishes: no review in a full step, not in the pool of a sample step")
us = units()
check(not any(k.startswith("samp/") and us[k]["kind"] in ("review", "settle", "re-review") for k in us)
      and all(us[f"samp/x{i}.gate-produce"]["status"] == "done" for i in range(1, 6)), "a sample step: no review batches after the gate")
check(sum(1 for f in state()["finished"] if f["output"].startswith("samp/") and f["why"] == "checked in unit") == 6
      and len(state()["pool"]) == 6, "each produce output finishes as `checked in unit` and joins the pool")
check("samp done=" in drv("status", "--short").stdout and "sample pool: 6 unsampled in samp" in drv("status", "--short").stdout,
      "status --short: a step line and the sample pool line")
out = drv("sample", "--step", "samp", "--every", "4", "--records", "2", "--seed", "3").stdout
check("sampled 3 of 6 unit(s) in 2 area(s)" in out, "sample picks ceil(n/every) per area, at least one: 2 of 5 and 1 of 1")
rrs = [u for u in units().values() if u["kind"] == "re-review" and u["step"] == "samp"]
check(len(rrs) == 3 and {u["area"] for u in rrs} == {"x", "y"} and all(u["sample"] for u in rrs), "the sampled units got a re-review each")
ids = {u["id"]: Path(u["changed"]).read_text().split() for u in rrs}
check(all(len(v) == 2 and Path(u["changed"]).name.startswith(u["root_unit"] + ".sample-1") for u, v in
          ((u, ids[u["id"]]) for u in rrs)) and all(p["sampled"] for p in state()["pool"]), "up to --records IDs written; the whole pool is marked")
check("sampled 0 of 0" in drv("sample", "--step", "samp").stdout, "a wave is sampled once")
got = {u["id"]: u for u in nxt() if u["kind"] == "re-review"}
r0 = rrs[0]
check(got[r0["id"]].get("packets") and all(Path(f).is_file() for f in got[r0["id"]]["packets"]), "a sampled re-review is handed out with packets")
drv("start", r0["id"])
(W / "e.tsv").write_text("", encoding="utf-8")
drv("done", r0["id"], "--errors-file", str(W / "none.tsv"))
check(any(f["output"] == r0["root"] and f["why"] == "no errors in the sample" for f in state()["finished"]), "no errors: the output finishes")
r1 = rrs[1]
drv("start", r1["id"])
bad = ids[r1["id"]][0]
(W / "e.tsv").write_text(f"{bad}\tthe scenario is wrong\n", encoding="utf-8")
drv("done", r1["id"], "--errors-file", str(W / "e.tsv"))
full = units()[f"samp/{r1['root_unit']}.re-review-full"]
check(not full["sample"] and len(Path(full["changed"]).read_text().split()) == len(ids_all := [
    json.loads(l)["id"] for l in (W / "samp" / r1["root_unit"] / "out.jsonl").read_text().splitlines()]), "errors on a sample queue a full re-review")
nxt()
drv("start", full["id"])
drv("done", full["id"], "--errors-file", str(W / "e.tsv"))
rw = units()[f"samp/{r1['root_unit']}.rework"]
check(rw["kind"] == "fix" and Path(rw["fix_list"]).read_text().split() == [bad] and Path(rw["errors"]).read_text() == (W / "e.tsv").read_text()
      and "rework" in drv("status", "--short").stdout, "errors on a full re-review queue a rework fix unit")
line = next((u for u in nxt() if u["id"] == rw["id"]), None)
check(line is not None and "brief" not in line and line["brief_was"] == str(W / "bp.md") and line["step"] == "samp",
      "the rework is handed out with no brief (dispatch falls back to kinds/fix.md), brief_was = the root brief, and its step")
check(got[r0["id"]]["brief_was"] == str(W / "bp.md") and got[r0["id"]]["step"] == "samp", "a re-review carries brief_was and step")
drv("fail", rw["id"], "--reason", "no runner")
check("has no brief" in drv("requeue", rw["id"], ok=False).stderr, "requeue refuses a brief-less unit with no brief, plan entry or kind file")
(W / ".claude" / "skills" / "corpus-unit" / "kinds").mkdir(parents=True)
(W / ".claude" / "skills" / "corpus-unit" / "kinds" / "fix.md").write_text("fix kind", encoding="utf-8")
check("queued again" in drv("requeue", rw["id"]).stdout and units()[rw["id"]]["status"] == "queued", "requeue accepts it when the shipped kind file exists")
check(any(u["id"] == rw["id"] for u in nxt()), "the requeued rework is handed out again")
drv("start", rw["id"])
write(rw["id"], [{"id": bad, "scenario": "v2"}])
drv("done", rw["id"])
nxt()
check(units()[rw["id"] + ".gate-fix"]["status"] == "done" and not any(u["kind"] == "re-review" and u["id"].startswith(rw["id"]) for u in units().values())
      and any(f["output"] == r1["root"] and f["why"] == "checked in unit" for f in state()["finished"]) and len(state()["pool"]) == 6,
      "the rework goes gate -> end and is not pooled again")

# --- unit packets: a step with a `packet` plan builds <folder>/packet/ when next hands the unit out
p["steps"]["pk"] = {"gates": [], "packet": {"rules": ["4"], "traces": True}}
(W / "run-plan.json").write_text(json.dumps(p), encoding="utf-8")
st = state()
st["plan"], st["concurrency"] = p, 50
(W / "driver" / "state.json").write_text(json.dumps(st), encoding="utf-8")
(W / "catalog" / "t" / "rules.md").write_text("# Rules\n\n## 4. Quotes\n\nQuote the source.\n\n## 5. Other\n\nx\n", encoding="utf-8")
(W / "catalog" / "t" / "traces").mkdir()
(W / "catalog" / "t" / "traces" / "a.md").write_text("# T\n\n## foo flow\n\nfoo happens here\n", encoding="utf-8")
(W / "given-pk.jsonl").write_text(json.dumps({"id": "T-VAL-PK-001", "scenario": "p"}) + "\n", encoding="utf-8")
drv("add", "--kind", "produce", "--step", "pk", "--area", "p", "--unit", "p1", "--records", str(W / "given-pk.jsonl"),
    "--trace-match", "foo", "--trace-match", "bar")
check(units()["pk/p1"]["trace_match"] == ["foo", "bar"], "add --trace-match is stored on the unit")
h = [u for u in nxt() if u["id"] == "pk/p1"][0]
check(not h.get("packets_error") and h.get("packets") and all(Path(f).is_file() and "packet" in Path(f).parts for f in h["packets"]),
      f"a produce unit with --records gets unit packets: {h.get('packets_error')}")
check(h["packets"][-1].endswith("context.md") and "Quote the source" in Path(h["packets"][-1]).read_text(encoding="utf-8")
      and "foo happens" in Path(h["packets"][-1]).read_text(encoding="utf-8"), "the unit's context.md (rules, matched trace) is handed out")

# --- concurrency from unit wall time measured by the driver
st = state()
now = time.time()
for i in range(10):
    uid = f"late/u{i}"
    st["units"][uid] = dict(id=uid, kind="produce", step="late", area="x", unit=f"u{i}", status="done", deps=[], created=now,
                            started=now - 1000 + i * 10, ended=now - 1000 + i * 10 + (10 if i < 5 else 60), root=uid,
                            root_unit=f"u{i}")
(W / "driver" / "state.json").write_text(json.dumps(st), encoding="utf-8")
check("SUGGEST concurrency" in drv("status").stdout, "status suggests a lower concurrency when units take longer")

log = (W / "driver/log.jsonl").read_text(encoding="utf-8").splitlines()
check(len(log) > 20 and all(json.loads(l)["event"] for l in log), "every step is in the append-only log")
shutil.rmtree(W, ignore_errors=True)
print("ALL PASSED")

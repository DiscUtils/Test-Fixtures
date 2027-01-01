#!/usr/bin/env python3
"""Queue driver for a corpus run. dispatch.py (or an orchestrator) calls it and runs the workers; the driver itself never calls a model, never dispatches, and never sends anything to a running worker.

Usage (from the repository root; every command takes --fs <fs> and --work <dir>, default .corpus-work/<fs>):
    driver.py init     [--plan <work>/run-plan.json] [--concurrency N] [--force]
    driver.py replan   [--plan <work>/run-plan.json] [--concurrency N]   take the plan's steps again, keeping the units (N 0: a pause)
    driver.py add      --kind produce|fix|settle|xref|script --step S --area A --unit U [--brief B] [--model M]
                       [--fix-list L] [--before X] [--ref PLACEHOLDER] [--agent corpus-judge] [--after UNIT ...] [--records FILE] [--trace-match REGEX ...]
    driver.py next    [--max N] [--reclaim]  ready units up to the concurrency (--reclaim: units handed out earlier and never started too), one JSON object per line (with "agent": the agent type
                                        to dispatch it as, corpus-worker); runs ready gates itself
                                        (with driver.lock released while their commands run) and builds review packets
    driver.py start    ID [--pid P ...] lock the unit folder (a second writer is refused); record PIDs the unit starts
    driver.py done     ID [--disputes-file F] [--errors-file F]
    driver.py fail     ID --reason TEXT
    driver.py set-brief --step S --kind K --brief B [--model M] [--force]   brief and model of the queued units of a kind the
                                        driver created (re-review, fix of a rework) that have none (--force: all queued ones)
    driver.py requeue  ID [--brief B] [--model M]   a failed unit queued again (no brief: its step's `briefs` entry)
    driver.py dismiss  ID --by RERUN    a failed unit whose work the unit RERUN did: no longer a failure, never merged
    driver.py done ID --again          a settle or fix unit check-fix-scope.py failed, after its out.jsonl was repaired
    driver.py retry-gate ID            re-run a failed gate (ID: the gate or the unit it checks) after the output was fixed
    driver.py question ID TEXT          record a question for the user (questions.md and the log)
    driver.py status [--short]          one table per step, failures, open xrefs, disputes, a concurrency suggestion; --short: one
                                        line per step, then a line each for failures, questions, disputes, sample pool, rework
    driver.py sample   --step S [--every 4] [--records 5] [--seed N]   queue re-reviews of a sample of the step's pooled outputs
    driver.py merge-ready [--step S]    exit 1 while a unit of the step or any xref unit is open
    driver.py budget   --step S [--units N] [--hours H]

Run plan, <work>/run-plan.json: {"concurrency": N, "trailer": "<last line of wave.py's commit messages>", "steps": {"<step>": {"gates": ["<command>", ...], "review_batches": N,
"units": N, "hours": H}}}. Every step of a produce, fix or settle unit must be in it with a `gates` list (empty only on purpose).
A step may also have "review": "sample" (default "full"), "packet": {"rules": ["4"], "traces": true}, and "briefs":
{"<kind>": ["<brief>", "<model>"]}: the brief and model of the units of that kind the driver creates (review batches,
re-reviews, settles, reworks). A review batch with no model from there runs on Haiku (DEFAULT_MODEL); other units default to
dispatch.py's Sonnet.
A step whose units write no out.jsonl (writers edits catalog/<fs>/sources.json; dups write decisions elsewhere) says `"output": "none"`:
its units go gate -> end (the gates run as written; name the files they check, not {out}), with no review, sample or pool, and
`next` never reads a missing out.jsonl. A packet build that fails (`packets_error` in a handed-out line) fails the unit in dispatch.py
without starting its worker.
A gate command may use {out} (the output checked), {unit} (the gate's folder), {fs} and {work}; it runs from the current folder.

Unit kinds:
  produce  a worker writes <step>/<unit>/out.jsonl; then gate -> review (review_batches units) -> settle -> gate -> re-review -> end
  settle   created by the pipeline when an output's reviews are back (or added with --before): given.jsonl is the records it was
           given and fix-list.txt their IDs; it writes all of them, changed or not, plus new cases, to out.jsonl
  fix      added with --fix-list (record IDs, `+ID` for a new record) and --before (the records it is given); then gate -> re-review
  xref     one per `ref:<area>/<description>` placeholder in a finished produce, settle or fix output; the worker writes
           resolved.tsv (`<placeholder><TAB><ID>`), which merge.py applies; merge-ready refuses while one is open. A placeholder
           into an area with no record in catalog/<fs>/cases.jsonl yet makes no unit: it goes to
           <work>/xref-held.tsv (`ref<TAB>area<TAB>from unit`), a lead for that area, and merge.py turns it into a note
  sample steps ("review": "sample"): a produce or fix unit goes gate -> end ("checked in unit") and joins the step's pool; no review
           batches, no settle. `sample` takes the pooled outputs not yet sampled (once per wave), picks ceil(n/every) per area (at
           least one; with --whole every output and all its records, as a full re-review), writes <step>/<unit>.sample-<k>.ids (up to --records IDs) and queues a re-review (sample) of those.
           `done --errors-file F` (`ID<TAB>what is wrong`, may be empty or missing): errors on a sampled re-review queue a full
           re-review of the unit; on a full one a fix unit <unit>.rework (fix list = the error IDs, errors.tsv, brief and model of
           the step's `briefs` entry for `fix`, else no brief (dispatch.py: its kind file) and the root unit's model; every unit the driver creates
           carries `brief_was`, the root unit's brief, in its line) that goes gate -> end and is not resampled; no errors finish the output.
  script   a fetch, extractor, map or assembler run: no gates, no review
`done` of a settle or fix unit runs check-fix-scope.py (--before = given.jsonl, record IDs only, a settle may add records) and fails
the unit on a change outside its list; the changed IDs (changed.txt) go to the re-review. There is one re-review and no second
settle: `done` of a re-review takes --disputes-file (`ID<TAB>question` per line) and creates a dispute unit (kind fix) whose only
allowed change is appending `open` entries of kind dispute to those IDs; `next` gives the set-open.py command (`run`) that writes its
out.jsonl, and its `done` ends the output. Disputes are listed under `open` in the state and counted by status.
A gate that fails fails its gate unit and stops that output; fix the output and run `retry-gate`. Gates run with driver.lock released:
the gate is marked running and saved, its commands run, and the result is recorded only if the gate is still that run; a gate left
running by a driver call that died is taken by `retry-gate`. When a produce output passes its gate, the driver splits its records
into the step's review_batches (in order, equal parts) and writes each review unit's batch.jsonl and packet-<n>.md (packets.py, from
the current folder as the repository root); `next` hands a review out with `batch_records` and `packets` (or `packets_error`). A produce, fix or settle unit of a step with a
`packet` plan and records (given.jsonl; produce: `add --records`) gets <folder>/packet/ built when `next` hands it out (`packets`).
driver.lock holds the pid of its holder; it is stale when that process is gone or the lock is older than an hour.
state.json is written only when a command changed it; `status` and `merge-ready` never write it.
`done` and `fail` kill the processes recorded with `start --pid` that are still alive (logged as reap).
Budgets: `next` hands out no unit of a step whose started units or summed hours reached its budget (gates and dispute units do not
count); status reports the step as stopped and what is left.
Concurrency: the driver times every unit from start to done. Per step and kind, once 10 units are done, when the median of the last
5 is above 1.5x the median of the first 5, status suggests concurrency x first / last.
Files under --work: driver/state.json (rewritten atomically under driver/driver.lock), driver/log.jsonl (one event per line),
questions.md, and per unit <step>/<unit>/LOCK, pids, given.jsonl, fix-list.txt, gates.log, fix-scope.log, changed.txt.
Exit codes: 0 ok, 1 refused (lock held, gate or scope failure, not merge-ready), 2 bad input. Python 3.9+, stdlib only.
"""
import argparse
import collections
import json
import os
import random
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
sys.path.insert(0, str(HERE))
import casebook  # noqa: E402
# The shipped brief of a unit kind, where it is not named as the kind (dispatch.py and triage.py read it here)
KIND_FILES = {"re-review": "review", "settle": "review", "xref": "elaborate", "repair": "fix"}
KINDS = Path(".claude/skills/corpus-unit/kinds")      # from the repository root
OPEN = ("queued", "ready", "running")
RECLAIM_AFTER = float(os.environ.get("CORPUS_RECLAIM_AFTER", 300))   # seconds a handed-out, unstarted unit is left to its dispatcher before --reclaim takes it back
DEFAULT_MODEL = {"review": "haiku"}   # model of a driver-created unit kind when neither the plan nor the orchestrator names one
LOCK_MAX_AGE = 3600            # seconds; a lock whose pid is alive is still stale past this (a hung driver call)
def kind_file(kind):
    """the shipped brief of a unit kind, from the repository root"""
    return KINDS / f"{KIND_FILES.get(kind, kind)}.md"


def placeholders(path):
    """the ref: placeholders of an out.jsonl: a string that is one, whole (as merge.py replaces it), and those inside prose"""
    def walk(v):
        if isinstance(v, str):
            if v.startswith("ref:") and "/" in v and not re.search(r"[\t\n]", v):
                yield v
            else:
                yield from (m.group(0).strip() for m in REF.finditer(v))
        elif isinstance(v, (list, dict)):
            for x in v.values() if isinstance(v, dict) else v:
                yield from walk(x)
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            yield from walk(json.loads(line)) if line.strip() else ()
        except json.JSONDecodeError:
            yield from (m.group(0).strip() for m in REF.finditer(line))


REF = re.compile(r"ref:[A-Za-z0-9_-]+/(?:[^\"\\,;\]\)\t\n.]|\.(?![\s\"]|$))+")   # in prose it ends at `)` or a sentence-ending `.`


def listed_and_bases(text, fix_ids):
    """the lines of `text` (records) that a fix list names, and those of the bases they start from"""
    lines, recs = [l for l in text.splitlines() if l.strip()], {}
    for line in lines:
        r = json.loads(line)
        recs[r.get("id")] = r
    want, todo = set(), [i.lstrip("+") for i in fix_ids]
    while todo:
        i = todo.pop()
        if i in want or i not in recs:
            continue
        want.add(i)
        todo += [b["base"] for b in recs[i].get("build") or [] if isinstance(b, dict) and isinstance(b.get("base"), str)]
    return "".join(l + "\n" for l in lines if json.loads(l).get("id") in want)


class Refused(Exception):
    pass


def ids_in(path):
    return [json.loads(l)["id"] for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def is_empty(path):
    return Path(path).is_file() and not Path(path).read_text(encoding="utf-8").strip()


def pid_alive(pid):
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, creationflags=NO_WINDOW).stdout
        return str(pid) in out.split()
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def lock_stale(lock):
    """a driver.lock whose writer is gone: its pid is not alive, or it is older than LOCK_MAX_AGE (a hung driver)"""
    try:
        age = time.time() - lock.stat().st_mtime
        pid = lock.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return False
    if age > LOCK_MAX_AGE:
        return True
    if not pid.isdigit():
        return age > 5                         # created but its pid not written yet
    return not pid_alive(int(pid))


def unlink_lock(lock):
    """delete the lock; Windows refuses for a moment while another driver call has it open to read its pid"""
    for _ in range(50):
        try:
            return lock.unlink(missing_ok=True)
        except PermissionError:
            time.sleep(0.05)
    lock.unlink(missing_ok=True)


class Driver:
    def __init__(self, work, readonly=False):
        self.work = Path(work)
        self.dir = self.work / "driver"
        self.state_file = self.dir / "state.json"
        self.readonly = readonly
        self.saved, self.held = None, False

    def acquire(self):
        """take driver.lock (waiting up to 20 s) and load the state"""
        self.dir.mkdir(parents=True, exist_ok=True)
        lock = self.dir / "driver.lock"
        for n in range(200):
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                break
            except (FileExistsError, PermissionError) as e:   # PermissionError: Windows, a lock that is just being deleted
                if n % 10 == 0 and isinstance(e, FileExistsError) and lock_stale(lock):
                    unlink_lock(lock)       # a driver that died holding it
                    self.log("stale-lock")
                    continue
                time.sleep(0.1)
        else:
            raise Refused("driver.lock is held by another driver call")
        self.held = True
        self.saved = self.state_file.read_text(encoding="utf-8") if self.state_file.is_file() else None
        self.s = json.loads(self.saved) if self.saved is not None else None

    def release(self, save=True):
        """write the state if it changed (never for a read-only command), then drop driver.lock"""
        if not self.held:
            return
        self.held = False
        try:
            text = json.dumps(self.s, indent=1, sort_keys=True) if save and self.s is not None and not self.readonly else None
            if text is not None and text != self.saved:
                tmp = self.state_file.with_suffix(".new")
                tmp.write_text(text, encoding="utf-8")
                for _ in range(50):
                    try:
                        os.replace(tmp, self.state_file)
                        break
                    except PermissionError:
                        time.sleep(0.1)
                self.saved = text
        finally:
            unlink_lock(self.dir / "driver.lock")

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release(save=exc[0] is None or exc[0] is Refused)

    def log(self, event, **kw):
        kw.update(t=round(time.time(), 1), event=event)
        with open(self.dir / "log.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(kw, sort_keys=True) + "\n")

    def need(self):
        if self.s is None:
            raise Refused("no queue: run `driver.py init` first")
        return self.s

    def unit(self, uid):
        u = self.need()["units"].get(uid)
        if u is None:
            raise Refused(f"no unit {uid}")
        return u

    def folder(self, u):
        return self.work / u["step"] / u["unit"]

    def step_plan(self, step):
        return self.s["plan"].get("steps", {}).get(step, {})

    def new(self, kind, step, area, unit, deps=(), **extra):
        uid = f"{step}/{unit}"
        if uid in self.need()["units"]:
            raise Refused(f"unit {uid} exists")
        u = dict(id=uid, kind=kind, step=step, area=area, unit=unit, status="queued", deps=list(deps), created=time.time(),
                 started=None, ended=None, model=None, root=None, root_unit=unit)
        u.update(extra)
        kb = (self.step_plan(step).get("briefs") or {}).get(kind)
        if kb and (extra.get("rework") or (kind in ("review", "re-review", "settle") and not extra.get("brief"))):
            # the step names a brief for the review batches, re-reviews, settles and reworks the driver creates (run-plan
            # "briefs": {kind: brief or [brief, model]}); a rework takes it over its root's
            if isinstance(kb, str):
                kb = [kb]
            if not (isinstance(kb, list) and kb and all(isinstance(x, str) for x in kb if x is not None) and kb[0]):
                raise ValueError(f"run-plan step {step}: briefs.{kind} must be a brief path or [brief, model]")
            u["brief"] = kb[0]
            if len(kb) > 1 and kb[1]:
                u["model"] = kb[1]
        rb = (self.s["units"].get(u.get("root")) or {}).get("brief")
        if rb and kind in ("review", "re-review", "settle", "fix") and not u.get("brief_was"):
            u["brief_was"] = rb               # the step's method: a worker with only a kind file reads it from the driver's line
        if not u.get("model") and kind in DEFAULT_MODEL:
            u["model"] = DEFAULT_MODEL[kind]      # conventions section 0, "Models": a review batch against a packet is mechanical
        self.s["units"][uid] = u
        self.folder(u).mkdir(parents=True, exist_ok=True)
        self.log("add", id=uid, kind=kind, area=area)
        return u

    def given(self, u, before, fix_ids):
        """put the records a settle or fix unit is given, and its list, into its folder"""
        if u["kind"] == "fix":   # no copy of a record that another unit may change meanwhile
            text = listed_and_bases(Path(before).read_text(encoding="utf-8"), fix_ids)
            (self.folder(u) / "given.jsonl").write_text(text, encoding="utf-8", newline="\n")
        else:
            shutil.copyfile(before, self.folder(u) / "given.jsonl")
        (self.folder(u) / "fix-list.txt").write_text("".join(f"{i}\n" for i in fix_ids), encoding="utf-8")
        u["before"], u["fix_list"] = str(self.folder(u) / "given.jsonl"), str(self.folder(u) / "fix-list.txt")

    def step_counts(self):
        """{step: [started units, hours]} of the units a budget counts (not gates, not dispute units), in one pass"""
        now, c = time.time(), {}
        for u in self.s["units"].values():
            if u["started"] and u["kind"] != "gate" and not u.get("disputes_of"):
                x = c.setdefault(u["step"], [0, 0.0])
                x[0] += 1
                x[1] += ((u["ended"] or now) - u["started"]) / 3600
        return c

    def budget_left(self, step, counts=None):
        b = self.step_plan(step)
        started, hours = (counts if counts is not None else self.step_counts()).get(step, (0, 0.0))
        over = (b.get("units") is not None and started >= b["units"]) or (b.get("hours") is not None and hours >= b["hours"])
        return not over, started, hours, b

    def ready(self, u):
        return u["status"] == "queued" and all(self.s["units"][d]["status"] == "done" for d in u["deps"])

    # ---- pipeline
    def add_gate(self, u, then, changed=None):
        return self.new("gate", u["step"], u["area"], f"{u['unit'] if u.get('rework') else u['root_unit']}.gate-{u['kind']}", deps=[u["id"]], root=u["root"],
                        root_unit=u["root_unit"], then=then, out=str(self.folder(u) / "out.jsonl"), changed=changed)

    def free(self, step, unit):
        """unit, or unit-2, unit-3 ... when the name is taken"""
        name, i = unit, 2
        while f"{step}/{name}" in self.s["units"]:
            name, i = f"{unit}-{i}", i + 1
        return name

    def no_output(self, step):
        """the step's run-plan entry says `"output": "none"`: its units write no out.jsonl (writers edits sources.json, dups write
        decisions elsewhere); gates run as written, then the unit ends; no review, sample or pool"""
        return self.step_plan(step).get("output") == "none"

    def advance(self, u, disputes=None, packets=None, errors=None):
        """queue what follows u in its output's fixed pipeline"""
        k = u["kind"]
        sample = self.step_plan(u["step"]).get("review") == "sample" or self.no_output(u["step"])   # no records: nothing to review or sample
        if k == "produce":
            self.add_gate(u, "end" if sample else "review")
        elif k in ("settle", "fix") and u.get("disputes_of"):
            self.finish(u, f"{len(Path(u['fix_list']).read_text(encoding='utf-8').split())} dispute(s) recorded as open entries")
        elif k in ("settle", "fix"):
            self.add_gate(u, "end" if sample else "re-review", changed=str(self.folder(u) / "changed.txt"))
        elif k == "gate" and u["then"] in ("end", "review") and not self.no_output(u["step"]) and is_empty(u["out"]):
            self.finish(u, "no records")   # a unit may rightly write none: nothing to review, sample or fix
        elif k == "gate" and u["then"] == "end":
            self.finish(u, "checked in unit")
            if not self.s["units"][u["deps"][0]].get("rework") and not self.no_output(u["step"]):
                self.s.setdefault("pool", []).append(dict(step=u["step"], area=u["area"], root=u["root"], root_unit=u["root_unit"],
                                                          out=u["out"], sampled=False))
        elif k == "gate" and u["then"] == "review":
            n = max(1, int(self.step_plan(u["step"]).get("review_batches", 1)))
            for i in range(1, n + 1):
                batch_records, pks, err = packets[i - 1] if packets and len(packets) == n else (None, None, None)
                r = self.new("review", u["step"], u["area"], f"{u['root_unit']}.review-{i}", deps=[u["id"]], root=u["root"],
                             root_unit=u["root_unit"], batch=i, of=n, records=u["out"], batch_records=batch_records,
                             packets=pks, packets_error=err)
                if err:
                    self.log("packets-failed", id=r["id"], error=err)
        elif k == "gate":
            if not Path(u["changed"]).read_text(encoding="utf-8").split():
                return self.finish(u, "no changed records to re-review")
            self.new("re-review", u["step"], u["area"], f"{u['root_unit']}.re-review", deps=[u["id"]], root=u["root"],
                     root_unit=u["root_unit"], changed=u["changed"], records=u["out"])
        elif k == "review":
            sibs = [x for x in self.s["units"].values() if x["kind"] == "review" and x["root"] == u["root"]]
            if all(x["status"] == "done" for x in sibs):
                st = self.new("settle", u["step"], u["area"], f"{u['root_unit']}.settle", deps=[x["id"] for x in sibs],
                              root=u["root"], root_unit=u["root_unit"], reviews=[str(self.folder(x)) for x in sibs])
                self.given(st, u["records"], ids_in(u["records"]))
                st["allow_new"] = True
        elif k == "re-review":
            if disputes:
                dpu = self.new("fix", u["step"], u["area"], f"{u['root_unit']}.disputes", root=u["root"], root_unit=u["root_unit"],
                               disputes_of=u["id"])
                ids = list(dict.fromkeys(line.split("\t", 1)[0] for line in disputes))
                self.given(dpu, u["records"], ids)
                (self.folder(dpu) / "disputes.tsv").write_text("".join(l + "\n" for l in disputes), encoding="utf-8")
                dpu["run"] = (f'"{sys.executable}" "{HERE / "set-open.py"}" "{dpu["before"]}" --questions '
                              f'"{self.folder(dpu) / "disputes.tsv"}" --kind dispute --unit {u["id"]} '
                              f'--out "{self.folder(dpu) / "out.jsonl"}"')
                self.s["open"].append(dict(output=u["root"], unit=dpu["id"], ids=ids))
            elif sample and errors:
                ids = list(dict.fromkeys(line.split("\t", 1)[0] for line in errors))
                if u.get("sample"):
                    r = self.new("re-review", u["step"], u["area"], self.free(u["step"], f"{u['root_unit']}.re-review-full"),
                                 root=u["root"], root_unit=u["root_unit"], records=u["records"], sample=False)
                    (self.folder(r) / "changed.txt").write_text("".join(f"{i}\n" for i in ids_in(u["records"])), encoding="utf-8")
                    r["changed"] = str(self.folder(r) / "changed.txt")
                    self.set_packets(r, [json.loads(l) for l in Path(u["records"]).read_text(encoding="utf-8").splitlines() if l.strip()])
                else:
                    rt = self.s["units"].get(u["root"], {})
                    fx = self.new("fix", u["step"], u["area"], self.free(u["step"], f"{u['root_unit']}.rework"), root=u["root"],
                                  root_unit=u["root_unit"], rework=True, model=rt.get("model"))   # no brief: the step's `briefs.fix`, else its kind file
                    self.given(fx, u["records"], ids)
                    (self.folder(fx) / "errors.tsv").write_text("".join(l + "\n" for l in errors), encoding="utf-8")
                    fx["errors"] = str(self.folder(fx) / "errors.tsv")
            else:
                self.finish(u, "no errors in the sample" if u.get("sample") else "no disputes left")

    def finish(self, u, why):
        self.s["finished"].append(dict(output=u["root"], why=why, t=time.time()))
        self.log("output-finished", id=u["root"], why=why)

    def run_gates(self, gates):
        """run gate units with driver.lock released: mark them running and save, release, run the commands, take the
        lock again and record each result if the gate is still the run this call started. {gate id: passed} for those recorded."""
        jobs = []
        for g in gates:
            g["status"], g["started"], g["ended"], g["runner"] = "running", time.time(), None, os.getpid()
            cmds = [c.format(out=g["out"], unit=str(self.folder(g)), fs=self.s["fs"], work=str(self.work))
                    for c in self.step_plan(g["step"]).get("gates", [])]
            n = max(1, int(self.step_plan(g["step"]).get("review_batches", 1))) if g["then"] == "review" else 0
            jobs.append((g["id"], g["started"], cmds, g["out"], self.folder(g), n))
        self.release()
        results = []
        try:
            for gid, started, cmds, out, folder, n in jobs:
                res = []
                for cmd in cmds:
                    t0 = time.time()
                    p = subprocess.run(cmd if os.name == "nt" else shlex.split(cmd), capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
                    res.append(dict(cmd=cmd, rc=p.returncode, s=round(time.time() - t0, 1)))
                    with (folder / "gates.log").open("a", encoding="utf-8") as fh:
                        fh.write(f"$ {cmd}\nexit {p.returncode}\n{p.stdout[-4000:]}{p.stderr[-4000:]}\n")
                pk = self.review_packets(gid, out, n) if n and not any(r["rc"] for r in res) else None
                results.append((gid, started, res, pk))
        finally:
            self.acquire()
        passed = {}
        for gid, started, res, pk in results:
            g = self.s["units"].get(gid)
            if g is None or g["status"] != "running" or g["started"] != started:
                self.log("gate-result-dropped", id=gid, why="the gate was changed while its commands ran")
                continue
            g["ended"], g["gates"] = time.time(), res
            g["status"] = "failed" if any(r["rc"] for r in res) else "done"
            g.pop("runner", None)
            self.log("gate-" + g["status"], id=gid, results=res)
            if g["status"] == "done":
                self.advance(g, packets=pk)
            passed[gid] = g["status"] == "done"
        return passed

    def review_packets(self, gid, out, n):
        """split a passed output into its n review batches and build each batch's packets in the review unit's folder
        (packets.py, from the current folder as the repository root). [(batch file, [packet files], error or None)]"""
        import packets
        g = self.s["units"][gid]
        lines = [l for l in Path(out).read_text(encoding="utf-8").splitlines() if l.strip()]
        size = -(-len(lines) // n) if lines else 0
        got, ctx = [], None
        try:
            for i in range(1, n + 1):
                folder = self.work / g["step"] / f"{g['root_unit']}.review-{i}"
                folder.mkdir(parents=True, exist_ok=True)
                for old in folder.glob("packet-*.md"):
                    old.unlink()
                part = lines[(i - 1) * size:i * size]
                (folder / "batch.jsonl").write_text("".join(l + "\n" for l in part), encoding="utf-8", newline="\n")
                err = None
                try:
                    ctx = ctx or packets.Context(self.s["fs"])
                    packets.build(ctx, [json.loads(l) for l in part], folder)
                except (packets.G.Fail, OSError, ValueError) as e:
                    err = f"packets.py: {e}"
                pks = sorted(folder.glob("packet-*.md"), key=lambda p: int(p.stem.split("-")[1]))
                got.append((str(folder / "batch.jsonl"), [str(p) for p in pks], err))
        finally:
            if ctx:
                ctx.close()
        return got

    def build_packets(self, jobs):
        """[(records, folder, packets.build kwargs)] -> [([packet files], error or None)], one packets.Context for all"""
        import packets
        got, ctx = [], None
        try:
            for recs, folder, kw in jobs:
                folder.mkdir(parents=True, exist_ok=True)
                for old in list(folder.glob("packet-*.md")) + [folder / "context.md"]:
                    old.unlink(missing_ok=True)
                err = None
                try:
                    ctx = ctx or packets.Context(self.s["fs"])
                    packets.build(ctx, recs, folder, **kw)
                except (packets.G.Fail, OSError, ValueError, TypeError) as e:
                    err = f"packets.py: {e}"
                pks = sorted(folder.glob("packet-*.md"), key=lambda p: int(p.stem.split("-")[1]))
                got.append(([str(p) for p in pks], err))
        finally:
            if ctx:
                ctx.close()
        return got

    def set_aside(self, u):
        """Write the forms that the enumeration passes dropped for lack of a mistake (enumerate/*/no-mistake.tsv) into a variation unit's
        folder, as its packet: the file, or None when the passes dropped none."""
        files = sorted((self.folder(u).parent.parent / "enumerate").glob("*/no-mistake.tsv"))
        rows = [line for f in files for line in f.read_text(encoding="utf-8").splitlines()[1:] if line.strip()]
        if not rows:
            return None
        out = self.folder(u) / "set-aside.tsv"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(["form\tpointer\twhy", *dict.fromkeys(rows)]) + "\n", encoding="utf-8", newline="\n")
        return out

    def set_packets(self, u, recs, sub="", **kw):
        """build the packets of recs into u's folder (or its `sub` folder), record `packets` or `packets_error` on u"""
        ((pks, err),) = self.build_packets([(recs, self.folder(u) / sub, kw)])
        u["packets"], u["packets_error"] = pks or None, err
        if err:
            self.log("packets-failed", id=u["id"], error=err)

    def xrefs(self, u):
        out = self.folder(u) / "out.jsonl"
        if not out.is_file():
            return
        have = {x["ref"] for x in self.s["units"].values() if x["kind"] == "xref"}
        held_file, numbered = self.work / "xref-held.tsv", None
        for ref in dict.fromkeys(placeholders(out)):
            if ref not in have:
                area = ref[4:].split("/", 1)[0]
                if numbered is None:
                    numbered = self.numbered_areas()
                if area.lower() not in numbered:   # nothing to resolve against: a lead for that area, not a unit that must fail
                    held = held_file.read_text(encoding="utf-8") if held_file.is_file() else ""
                    if not any(l.split("\t")[0] == ref for l in held.splitlines()):
                        held_file.write_text(held + f"{ref}\t{area}\t{u['id']}\n", encoding="utf-8", newline="\n")
                        self.log("xref-held", ref=ref, from_unit=u["id"])
                    continue
                n = sum(1 for x in self.s["units"].values() if x["kind"] == "xref" and x["area"] == area) + 1
                self.new("xref", "xref", area, f"{area}-{n:03d}", ref=ref, from_unit=u["id"])

    def numbered_areas(self):
        """the areas, lower case, with a record in the catalog"""
        return {str(r.get("area") or "").lower() for r in casebook.cases(Path("catalog") / self.s["fs"]).values()}

    def held_refs(self):
        """how many references are held, and for which areas (a misspelt area shows here)"""
        f = self.work / "xref-held.tsv"
        n = collections.Counter(l.split("\t")[1] for l in f.read_text(encoding="utf-8").splitlines() if l.count("\t") > 1) if f.is_file() else {}
        return f"{sum(n.values())} ({', '.join(f'{a} {c}' for a, c in sorted(n.items()))})" if n else ""

    def question(self, uid, text):
        q = dict(id=len(self.s["questions"]) + 1, unit=uid, text=text, t=time.time())
        self.s["questions"].append(q)
        with open(self.work / "questions.md", "a", encoding="utf-8") as fh:
            fh.write(f"- Q{q['id']} ({time.strftime('%Y-%m-%d %H:%M')}, {uid}): {text}\n")
        self.log("question", **q)

    def end_unit(self, u, status):
        u["status"], u["ended"] = status, time.time()
        (self.folder(u) / "LOCK").unlink(missing_ok=True)
        f = self.folder(u) / "pids"
        for pid in (int(x) for x in (f.read_text(encoding="utf-8").split() if f.is_file() else []) if x.isdigit()):
            if pid_alive(pid):
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
                else:
                    os.kill(pid, signal.SIGTERM)
                self.log("reap", id=u["id"], pid=pid)
                print(f"reaped leftover process {pid} of {u['id']}", file=sys.stderr)

    def suggestion(self):
        """[(step, kind, first median, last median, suggested concurrency)] from start-to-done times"""
        groups = {}
        for u in sorted(self.s["units"].values(), key=lambda x: x["ended"] or 0):
            if u["status"] == "done" and u["started"] and u["kind"] != "gate" and not u.get("disputes_of"):
                groups.setdefault((u["step"], u["kind"]), []).append(u["ended"] - u["started"])
        out = []
        for (step, kind), d in sorted(groups.items()):
            if len(d) >= 10:
                first, last = statistics.median(d[:5]), statistics.median(d[-5:])
                if first > 0 and last > 1.5 * first:
                    out.append((step, kind, first, last, max(1, int(self.s["concurrency"] * first / last))))
        return out


# ---- commands
def check_briefs(step, b):
    """a step's `briefs` entries: {kind: brief path or [brief path, model]}; refused at init/replan, not mid-run in new()"""
    for kind, kb in (b.get("briefs") or {}).items():
        kb = [kb] if isinstance(kb, str) else kb
        if not (isinstance(kb, list) and 1 <= len(kb) <= 2 and isinstance(kb[0], str) and kb[0]
                and all(x is None or isinstance(x, str) for x in kb)):
            raise Refused(f"run plan step {step}: briefs.{kind} must be a brief path or [brief, model]")


def cmd_init(d, a):
    if d.s is not None and not a.force:
        raise Refused(f"{d.state_file} exists (use --force to start a new queue)")
    plan_file = Path(a.plan) if a.plan else d.work / "run-plan.json"
    if not plan_file.is_file():
        raise Refused(f"{plan_file}: no run plan")
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    for step, b in plan.get("steps", {}).items():
        if not isinstance(b.get("gates", []), list):
            raise Refused(f"run plan step {step}: gates must be a list of commands")
        check_briefs(step, b)
    d.s = dict(fs=a.fs, concurrency=a.concurrency if a.concurrency is not None else plan.get("concurrency", 15), plan=plan, units={}, questions=[], open=[],
               finished=[], created=time.time())
    d.log("init", fs=a.fs, plan=plan)
    print(f"queue initialised in {d.dir}")


def cmd_replan(d, a):
    """take the steps of the run plan again (pre-flight adds steps after the fetch and anchor units ran); units are kept"""
    d.need()
    plan_file = Path(a.plan) if a.plan else d.work / "run-plan.json"
    if not plan_file.is_file():
        raise Refused(f"{plan_file}: no run plan")
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    for step, b in plan.get("steps", {}).items():
        if not isinstance(b.get("gates", []), list):
            raise Refused(f"run plan step {step}: gates must be a list of commands")
        check_briefs(step, b)
    used = {u["step"] for u in d.s["units"].values()}
    gone = sorted((used & set(d.s["plan"].get("steps", {}))) - set(plan.get("steps", {})))
    if gone:
        raise Refused(f"run plan drops steps that have units: {', '.join(gone)}")
    d.s["plan"] = plan
    if a.concurrency is not None or "concurrency" in plan:   # 0 hands out nothing new: a pause
        d.s["concurrency"] = a.concurrency if a.concurrency is not None else plan["concurrency"]
    d.log("replan", plan=plan)
    print(f"plan reloaded: {len(plan.get('steps', {}))} steps")


def cmd_add(d, a):
    d.need()
    if a.kind in ("produce", "fix", "settle") and "gates" not in d.step_plan(a.step):
        raise Refused(f"step {a.step} has no `gates` in the run plan")
    if a.kind == "fix" and not (a.fix_list and a.before):
        raise Refused("a fix unit needs --fix-list and --before (an explicit list of records)")
    if a.kind == "settle" and not a.before:
        raise Refused("a settle unit needs --before: the records it is given")
    if a.kind == "xref" and not (a.ref or "").startswith("ref:"):
        raise Refused("an xref unit needs --ref ref:<area>/<description>")
    for dep in a.after or []:
        if dep not in d.s["units"]:
            raise Refused(f"--after {dep}: no such unit")
    if a.records and a.kind != "produce":
        raise Refused("--records belongs to a produce unit (fix and settle units are given --before)")
    u = d.new(a.kind, a.step, a.area, a.unit, deps=a.after or [], brief=a.brief, model=a.model, ref=a.ref, agent=a.agent,
              trace_match=a.trace_match or None)
    u["root"] = u["id"]
    if a.records:
        shutil.copyfile(a.records, d.folder(u) / "given.jsonl")
    if a.kind == "fix":
        listed = [l.split("#", 1)[0].strip() for l in Path(a.fix_list).read_text(encoding="utf-8").splitlines()]
        d.given(u, a.before, [x for x in listed if x])
    elif a.kind == "settle":
        d.given(u, a.before, ids_in(a.before))
        u["allow_new"] = True
    print(u["id"])


def cmd_next(d, a):
    d.need()
    while True:                        # gates are scripts: run them here (lock released), which may make more units ready
        gates = sorted((u for u in d.s["units"].values() if u["kind"] == "gate" and d.ready(u)), key=lambda x: x["created"])
        if not gates:
            break
        d.run_gates(gates)
    s = d.need()
    for u in s["units"].values() if a.reclaim else ():  # handed out earlier, never started (its caller stopped or died)
        # only after RECLAIM_AFTER seconds: a second dispatcher must not take units the first was just handed
        if u["status"] == "ready" and u["kind"] != "gate" and time.time() - (u.get("handed") or 0) > RECLAIM_AFTER:
            u["status"] = "queued"
            d.log("requeued-ready", id=u["id"])
    busy = sum(1 for u in s["units"].values() if u["status"] in ("running", "ready") and u["kind"] != "gate")
    slots = max(0, min(a.max or s["concurrency"], s["concurrency"] - busy))
    order = ("re-review", "settle", "fix", "review", "xref", "produce", "script")
    counts = d.step_counts()           # handing out does not start a unit: the counts hold for the whole loop
    for u in sorted(s["units"].values(), key=lambda x: (order.index(x["kind"]) if x["kind"] in order else 9, x["created"])):
        if slots <= 0:
            break
        if u["kind"] == "gate" or not d.ready(u) or not (u.get("disputes_of") or d.budget_left(u["step"], counts)[0]):
            continue
        u["status"] = "ready"
        u["handed"] = time.time()
        slots -= 1
        pk, given = d.step_plan(u["step"]).get("packet"), d.folder(u) / "given.jsonl"
        if pk and given.is_file() and u["kind"] in ("produce", "fix", "settle") and not u.get("disputes_of"):
            d.set_packets(u, [json.loads(l) for l in given.read_text(encoding="utf-8").splitlines() if l.strip()], sub="packet",
                          rules=tuple(pk.get("rules", ())), traces=bool(pk.get("traces")), trace_match=tuple(u.get("trace_match") or ()))
            if (d.folder(u) / "packet" / "context.md").is_file() and u["packets"] is not None:
                u["packets"].append(str(d.folder(u) / "packet" / "context.md"))
        if u["kind"] == "produce" and u["id"].startswith("variation/") and (aside := d.set_aside(u)):
            u["packets"] = [str(aside)]
        bf = d.folder(u) / "batch.jsonl"
        if u["kind"] == "review" and u.get("packets_error") and bf.is_file():   # a review whose packet build failed: rebuilt now (the list may be fixed)
            d.set_packets(u, [json.loads(l) for l in bf.read_text(encoding="utf-8").splitlines() if l.strip()])
        keys = ("step", "from_unit", "brief", "brief_was", "model", "before", "fix_list", "changed", "records", "reviews", "batch", "batch_records", "packets",
                "packets_error", "ref", "run", "errors", "sample")
        print(json.dumps(dict(id=u["id"], kind=u["kind"], area=u["area"], folder=str(d.folder(u)), agent=u.get("agent") or "corpus-worker",
                              **{k: u[k] for k in keys if u.get(k) is not None})))
        d.log("handed-out", id=u["id"])


def cmd_start(d, a):
    u = d.unit(a.id)
    lock = d.folder(u) / "LOCK"
    try:                               # the folder lock is the one-writer rule, checked first
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise Refused(f"{lock} exists: the folder has a writer ({lock.read_text(encoding='utf-8', errors='replace').strip()})")
    os.write(fd, json.dumps(dict(unit=a.id, t=time.time())).encode())
    os.close(fd)
    why = None
    if u["kind"] == "gate":
        why = f"{a.id} is a gate: `next` runs it"
    elif u["status"] not in ("queued", "ready"):
        why = f"{a.id} is {u['status']}, not ready to start"
    elif u["status"] != "ready" and not d.ready(u):
        why = f"{a.id} waits on {[x for x in u['deps'] if d.s['units'][x]['status'] != 'done']}"
    elif not (u.get("disputes_of") or d.budget_left(u["step"])[0]):
        why = f"step {u['step']} is at its budget"
    if why:
        lock.unlink(missing_ok=True)
        if u["status"] == "ready" and u["kind"] != "gate":
            u["status"] = "queued"     # handed out but not started: `next` hands it out again
        raise Refused(why)
    u["status"], u["started"] = "running", time.time()
    if a.pid:
        with open(d.folder(u) / "pids", "a", encoding="utf-8") as fh:
            fh.write("".join(f"{p}\n" for p in a.pid))
    d.log("start", id=a.id, pids=a.pid or [])
    print(f"{a.id} started; folder {d.folder(u)}")


def cmd_done(d, a):
    u = d.unit(a.id)
    if a.again and (a.errors_file or a.disputes_file):
        raise Refused("--again takes no --errors-file or --disputes-file")
    if a.again and u["status"] == "failed" and u["kind"] in ("settle", "fix") and "check-fix-scope" in (u.get("reason") or ""):
        u["status"] = "running"        # its out.jsonl was repaired after check-fix-scope refused it
        if u.get("ended") and u.get("started"):
            u["started"] = time.time() - (u["ended"] - u["started"])   # the step's hours count the work, not the wait
    if u["status"] != "running":
        raise Refused(f"{a.id} is not running")
    disputes = None
    if a.disputes_file:
        if u["kind"] != "re-review":
            raise Refused("--disputes-file belongs to a re-review")
        disputes = [l.rstrip("\r") for l in Path(a.disputes_file).read_text(encoding="utf-8").splitlines() if l.strip()]
        bad = [l for l in disputes if len(l.split("\t", 1)) != 2 or not l.split("\t", 1)[1].strip()]
        if bad:
            raise Refused(f"{a.disputes_file}: lines must be ID<TAB>question: {bad[0][:80]}")
    errors = None
    if a.errors_file:
        if u["kind"] != "re-review":
            raise Refused("--errors-file belongs to a re-review")
        f = Path(a.errors_file)
        raw = [l.rstrip("\r") for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.is_file() else []
        errors = []
        for l in raw:                          # a line with no tab continues the entry above (a worker wrapped its text)
            if "\t" not in l and errors:
                errors[-1] += " " + l.strip()
            else:
                errors.append(l)
        bad = [l for l in errors if len(l.split("\t", 1)) != 2 or not l.split("\t", 1)[1].strip()]
        if bad:
            raise Refused(f"{a.errors_file}: lines must be ID<TAB>what is wrong: {bad[0][:80]}")
    if u["kind"] == "xref":
        res = d.folder(u) / "resolved.tsv"
        mine = [l.rstrip("\r").split("\t") for l in res.read_text(encoding="utf-8").splitlines()] if res.is_file() else []
        mine = [p for p in mine if p[0] == u["ref"]]
        if not mine:
            raise Refused(f"{res}: no line `{u['ref']}<TAB><ID>`")
        if not any(len(p) > 1 and re.fullmatch(r"[+A-Za-z0-9][A-Za-z0-9_.+-]*", p[1].strip()) and p[1].strip().lower() != "none" for p in mine):
            raise Refused(f"{res}: the ID of `{u['ref']}` is `{mine[0][1].strip() if len(mine[0]) > 1 else ''}`, not a record ID; "
                          f"fail the unit with a lead instead of resolving it to none")
    if u["kind"] in ("settle", "fix"):
        out = d.folder(u) / "out.jsonl"
        p = subprocess.run([sys.executable, str(HERE / "check-fix-scope.py"), "--fix-list", u["fix_list"], "--before", u["before"],
                            "--after", str(out), "--changed-out", str(d.folder(u) / "changed.txt"), "--verbose"]
                           + (["--allow-new"] if u.get("allow_new") else []) + (["--open-only"] if u.get("disputes_of") else []),
                           capture_output=True, text=True)
        (d.folder(u) / "fix-scope.log").write_text(p.stdout + p.stderr, encoding="utf-8")
        if p.returncode:
            d.end_unit(u, "failed")
            u["reason"] = "changes outside the fix list (check-fix-scope.py)"
            d.log("fail", id=a.id, reason=u["reason"])
            raise Refused(f"{a.id}: changes outside the fix list:\n{(p.stdout + p.stderr).strip()[:2000]}")
    d.end_unit(u, "done")
    d.log("done", id=a.id, disputes=len(disputes or []))
    if u["kind"] in ("produce", "settle", "fix"):
        d.xrefs(u)
    d.advance(u, disputes=disputes, errors=errors)
    print(f"{a.id} done")


def cmd_fail(d, a):
    u = d.unit(a.id)
    if u["status"] not in OPEN:
        raise Refused(f"{a.id} is not open")
    d.end_unit(u, "failed")
    u["reason"] = a.reason
    d.log("fail", id=a.id, reason=a.reason)
    print(f"{a.id} failed: {a.reason}")


def cmd_set_brief(d, a):
    """give the queued units of a step and kind that the driver created (re-reviews, reworks) a brief and a model"""
    d.need()
    n = 0
    for u in d.s["units"].values():
        if u["step"] == a.step and u["kind"] == a.kind and u["status"] in ("queued", "ready") and (a.force or not u.get("brief")):
            u["brief"] = a.brief
            if a.model:
                u["model"] = a.model
            n += 1
    d.log("set-brief", step=a.step, kind=a.kind, brief=a.brief, model=a.model, units=n)
    print(f"{n} unit(s) given {a.brief}")


def cmd_requeue(d, a):
    """a failed unit (not a gate) that failed for a cause outside its work (no brief, a dead runner): queued again, its folder
    unlocked; --brief/--model replace its brief and model, else a unit without a brief takes its step's `briefs` entry"""
    u = d.unit(a.id)
    if u["status"] != "failed" or u["kind"] == "gate":
        raise Refused(f"{a.id} is not a failed unit")
    if a.brief:
        if u.get("brief") and u["brief"] != a.brief:
            u["brief_was"] = u["brief"]       # a repair brief reads the unit's own brief from the driver's line
        u["brief"] = a.brief
    elif not u.get("brief"):
        b = (d.step_plan(u["step"]).get("briefs") or {}).get(u["kind"])
        if b:
            b = [b] if isinstance(b, str) else list(b)
            u["brief"], m = b[0], (b[1] if len(b) > 1 else None)
            if m:
                u["model"] = m
    if not u.get("brief") and (d.work / "briefs" / f"{u['step']}-{u['kind']}.md").is_file():
        u["brief"] = str(d.work / "briefs" / f"{u['step']}-{u['kind']}.md")   # dispatch.py's default brief of a driver-made unit
    if a.model:
        u["model"] = a.model
    kind_files = [d.work / "kinds" / f"{u['kind']}.md", kind_file(u["kind"])]
    if not u.get("brief") and not any(f.is_file() for f in kind_files):   # dispatch.py resolves the kind file itself
        raise Refused(f"{a.id} has no brief: give --brief, a `briefs` entry for {u['kind']} in its step of run-plan.json, "
                      f"or a kind file {kind_files[1]}")
    for f in ("LOCK", "DONE"):
        (d.folder(u) / f).unlink(missing_ok=True)
    u["status"] = "queued"
    u.pop("reason", None)
    u["started"] = u["ended"] = None
    d.log("requeue", id=a.id, brief=u.get("brief"), model=u.get("model"))
    print(f"{a.id} queued again with {u.get('brief') or 'its kind file'}")


def cmd_dismiss(d, a):
    """a failed unit whose work a rerun unit (--by) did: it no longer stops dispatch.py; its output is never merged"""
    u = d.unit(a.id)
    if u["status"] != "failed":
        raise Refused(f"{a.id} is not failed")
    d.unit(a.by)
    u["status"] = "dismissed"
    u["dismissed_by"] = a.by
    d.log("dismiss", id=a.id, by=a.by)
    print(f"{a.id} dismissed, rerun by {a.by}")


def cmd_retry_gate(d, a):
    u = d.unit(a.id)
    gates = [u] if u["kind"] == "gate" else [g for g in d.s["units"].values() if g["kind"] == "gate" and a.id in g["deps"]]
    def orphaned(x):                   # left running by a driver call that died while its commands ran
        return x["status"] == "running" and not (x.get("runner") and pid_alive(x["runner"]))
    g = next((x for x in sorted(gates, key=lambda x: -x["created"]) if x["status"] == "failed" or orphaned(x)), None)
    if g is None:
        raise Refused(f"no failed gate of {a.id}")
    gid, folder = g["id"], d.folder(g)
    if not d.run_gates([g]).get(gid):
        raise Refused(f"{gid} failed again, see {folder / 'gates.log'}")
    print(f"{gid} passed")


def cmd_question(d, a):
    d.need()
    d.question(a.id, a.text)
    print(f"Q{len(d.s['questions'])} raised in {d.work / 'questions.md'}")


def cmd_sample(d, a):
    """queue re-reviews of a sample of the step's pooled outputs not yet sampled; every pooled output of the call is marked"""
    s = d.need()
    pool = [p for p in s.get("pool", []) if p["step"] == a.step and not p.get("sampled")]
    calls = s.setdefault("samples", {})
    k = calls.get(a.step, 0) + 1
    rnd = random.Random(f"{a.step}:{k if a.seed is None else a.seed}")
    areas = {}
    for p in pool:
        areas.setdefault(p["area"], []).append(p)
    picks = []
    for area in sorted(areas):
        items = sorted(areas[area], key=lambda p: p["root_unit"])
        picks += items if a.whole else rnd.sample(items, max(1, -(-len(items) // a.every)))
    jobs, queued = [], 0
    for p in picks:
        recs = [json.loads(l) for l in Path(p["out"]).read_text(encoding="utf-8").splitlines() if l.strip()]
        if not recs:
            continue
        chosen = range(len(recs)) if a.whole else sorted(rnd.sample(range(len(recs)), min(a.records, len(recs))))
        recs = [recs[i] for i in chosen]
        idf = d.work / p["step"] / f"{p['root_unit']}.sample-{k}.ids"
        idf.parent.mkdir(parents=True, exist_ok=True)
        idf.write_text("".join(f"{r['id']}\n" for r in recs), encoding="utf-8")
        name = d.free(p["step"], f"{p['root_unit']}.re-review" if f"{p['step']}/{p['root_unit']}.re-review" not in s["units"]
                      else f"{p['root_unit']}.re-review-{k}")
        r = d.new("re-review", p["step"], p["area"], name, root=p["root"], root_unit=p["root_unit"], changed=str(idf),
                  records=p["out"], sample=not a.whole)
        jobs.append((r, recs))
        queued += 1
    for (r, recs), (pks, err) in zip(jobs, d.build_packets([(recs, d.folder(r), {}) for r, recs in jobs])):
        r["packets"], r["packets_error"] = pks or None, err
        if err:
            d.log("packets-failed", id=r["id"], error=err)
        print(f"queued {r['id']} ({r['area']}): {len(recs)} record(s) of {r['records']}")
    for p in pool:
        p["sampled"] = True
    if pool:
        calls[a.step] = k
    d.log("sample", step=a.step, units=queued, pool=len(pool))
    print(f"sampled {queued} of {len(pool)} unit(s) in {len(areas)} area(s)")


def cmd_status_short(d):
    s = d.need()
    counts, by_step = d.step_counts(), {}
    for u in s["units"].values():
        by_step.setdefault(u["step"], []).append(u)
    for st, us in sorted(by_step.items()):
        c = {k: sum(1 for u in us if u["status"] == k) for k in ("queued", "ready", "running", "done", "failed")}
        ok, started, hours, b = d.budget_left(st, counts)
        print(f"{st} done={c['done']} running={c['running']} queued={c['queued'] + c['ready']} failed={c['failed']} "
              f"budget={started}/{b.get('units', '-')}u {hours:.1f}/{b.get('hours', '-')}h" + ("" if ok else " stopped"))
    failed = [u["id"] for u in s["units"].values() if u["status"] == "failed"]
    if failed:
        print(f"failed: {', '.join(failed[:10])}{' ...' if len(failed) > 10 else ''}")
    if s["questions"]:
        print(f"questions: {len(s['questions'])} open (questions.md)")
    if s["open"]:
        print(f"disputes: {sum(len(o['ids']) for o in s['open'])}")
    if d.held_refs():
        print(f"held references: {d.held_refs()}, xref-held.tsv")
    pool = [p for p in s.get("pool", []) if not p.get("sampled")]
    if pool:
        print(f"sample pool: {len(pool)} unsampled in {', '.join(sorted({p['step'] for p in pool}))}")
    rw = [u["id"] for u in s["units"].values() if u.get("rework") and u["kind"] == "fix" and u["status"] in OPEN]
    if rw:
        print(f"rework: {', '.join(rw[:10])}{' ...' if len(rw) > 10 else ''}")


def cmd_status(d, a):
    if a.short:
        return cmd_status_short(d)
    s = d.need()
    print(f"concurrency {s['concurrency']}; questions {len(s['questions'])}; outputs finished {len(s['finished'])}; "
          f"open disputes {sum(len(o['ids']) for o in s['open'])} in {len(s['open'])} output(s)")
    print("step\tqueued\tready\trunning\tdone\tfailed\tunits/budget\thours/budget\tstate")
    counts, by_step = d.step_counts(), {}
    for u in s["units"].values():
        by_step.setdefault(u["step"], []).append(u)
    for st, us in sorted(by_step.items()):
        c = {k: sum(1 for u in us if u["status"] == k) for k in ("queued", "ready", "running", "done", "failed")}
        ok, started, hours, b = d.budget_left(st, counts)
        print(f"{st}\t{c['queued']}\t{c['ready']}\t{c['running']}\t{c['done']}\t{c['failed']}\t{started}/{b.get('units', '-')}\t"
              f"{hours:.2f}/{b.get('hours', '-')}\t{'open' if ok else 'STOPPED at budget'}")
        if not ok:
            left = [u["id"] for u in us if u["status"] in ("queued", "ready")]
            print(f"  left in {st} ({len(left)}): {', '.join(left[:20])}{' ...' if len(left) > 20 else ''}")
    xo = [u["id"] for u in s["units"].values() if u["kind"] == "xref" and u["status"] in OPEN]
    print(f"open xref units: {len(xo)}" + (f" ({', '.join(xo[:10])})" if xo else "") + f"; held references: {d.held_refs() or 0}")
    for u in s["units"].values():
        if u["status"] == "failed":
            print(f"failed: {u['id']}: {u.get('reason') or 'gate failed, see gates.log; retry-gate after the fix'}")
    for step, kind, first, last, conc in d.suggestion():
        print(f"unit time {step}/{kind}: first {first:.0f}s, last {last:.0f}s; SUGGEST concurrency {conc}")


def cmd_merge_ready(d, a):
    s = d.need()
    blockers = [u["id"] for u in s["units"].values() if u["status"] in OPEN and (u["kind"] == "xref" or u["step"] == a.step)]
    if blockers:
        raise Refused(f"not merge-ready: {len(blockers)} open unit(s): {', '.join(sorted(blockers)[:20])}")
    print("merge-ready")


def cmd_budget(d, a):
    b = d.need()["plan"].setdefault("steps", {}).setdefault(a.step, {})
    if a.units is not None:
        b["units"] = a.units
    if a.hours is not None:
        b["hours"] = a.hours
    d.log("budget", step=a.step, budget=b)
    print(f"{a.step}: {b}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", default=os.environ.get("CORPUS_FS"))
    ap.add_argument("--work")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--plan")
    p.add_argument("--concurrency", type=int)
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("replan")
    p.add_argument("--plan")
    p.add_argument("--concurrency", type=int)
    p = sub.add_parser("add")
    p.add_argument("--kind", required=True, choices=["produce", "fix", "settle", "xref", "script"])
    for o in ("--step", "--area", "--unit"):
        p.add_argument(o, required=True)
    for o in ("--brief", "--model", "--fix-list", "--before", "--ref"):
        p.add_argument(o)
    p.add_argument("--agent", choices=["corpus-worker", "corpus-judge"], help="the agent type dispatch.py runs it as")
    p.add_argument("--after", nargs="*")
    p.add_argument("--records")
    p.add_argument("--trace-match", action="append")
    p_next = sub.add_parser("next")
    p_next.add_argument("--max", type=int)
    p_next.add_argument("--reclaim", action="store_true", help="first hand out again the units an earlier next handed out that were never started")
    p = sub.add_parser("start")
    p.add_argument("id")
    p.add_argument("--pid", nargs="*", type=int)
    p = sub.add_parser("done")
    p.add_argument("id")
    p.add_argument("--again", action="store_true")
    p.add_argument("--disputes-file")
    p.add_argument("--errors-file")
    p = sub.add_parser("fail")
    p.add_argument("id")
    p.add_argument("--reason", required=True)
    p = sub.add_parser("set-brief")
    p.add_argument("--step", required=True)
    p.add_argument("--kind", required=True)
    p.add_argument("--brief", required=True)
    p.add_argument("--model")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("requeue")
    p.add_argument("id")
    p.add_argument("--brief")
    p.add_argument("--model")
    p = sub.add_parser("dismiss")
    p.add_argument("id")
    p.add_argument("--by", required=True)
    sub.add_parser("retry-gate").add_argument("id")
    p = sub.add_parser("question")
    p.add_argument("id")
    p.add_argument("text")
    sub.add_parser("status").add_argument("--short", action="store_true")
    p = sub.add_parser("sample")
    p.add_argument("--step", required=True)
    p.add_argument("--every", type=int, default=4)
    p.add_argument("--records", type=int, default=5)
    p.add_argument("--whole", action="store_true")
    p.add_argument("--seed", type=int)
    sub.add_parser("merge-ready").add_argument("--step")
    p = sub.add_parser("budget")
    p.add_argument("--step", required=True)
    p.add_argument("--units", type=int)
    p.add_argument("--hours", type=float)
    for p in sub.choices.values():   # --fs and --work stand before or after the command
        for o in ("--fs", "--work"):
            p.add_argument(o, default=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if not a.work and not a.fs:
        print("error: --fs or --work is required", file=sys.stderr)
        return 2
    try:
        with Driver(a.work or f".corpus-work/{a.fs}", readonly=a.cmd in ("status", "merge-ready")) as d:
            globals()["cmd_" + a.cmd.replace("-", "_")](d, a)
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

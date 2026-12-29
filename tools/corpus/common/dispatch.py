#!/usr/bin/env python3
"""Run the driver's queue by script: hand out ready units, run each as a headless worker, record done or fail, close the wave.
No model session runs the loop (SI-104 item 4); an orchestrator session is needed only when this stops on an exception.

Usage, from the repository root:
    python tools/corpus/common/dispatch.py --fs <fs> [--work .corpus-work/<fs>] [--runner claude|work|command] [--limit 0.95]
           [--permission-mode acceptEdits] [--max-units N] [--poll 10] [--timeout 7200]
           [--wave "--step S --into catalog/<fs>/cases.jsonl --message TEXT" [--step-loop]]

Loop: `driver.py next --reclaim` (units an earlier run was handed and never started run again once they are RECLAIM_AFTER old); every unit it hands out is started (`driver.py start`) and run as a headless worker:
  --runner claude  `claude -p <prompt> --agent corpus-worker --model <model> --strict-mcp-config --output-format json`
  --runner work    `work_claude.py run` on the work account (the work-delegate skill), with the same agent and flags and
                   `--limit` (default 0.95: the usage share at which the wrapper stops a worker)
  --runner command --command "<line>"   any other wrapper; {prompt_file} {folder} {model} {unit} are filled in; its stdout is
                   read as `claude -p --output-format json` output when it parses
Model aliases (`sonnet`, `opus`) are pinned to a version for every worker by MODEL_ENV below, passed as environment variables.
The prompt starts "Invoke the corpus-unit skill first, then read your brief.", names the unit's brief and folder and passes the driver's
JSON line (packets, records, batch, sample). A unit the driver queued without a brief (a re-review, settle, fix, xref, repair) gets, in
order, <work>/briefs/<step>-<kind>.md, <work>/kinds/<kind>.md, then .claude/skills/corpus-unit/kinds/<kind>.md (relative to the repository root); with none
of them the unit fails and is not run. Dispute units
(`run` in their line) run their set-open.py command instead. When a worker exits: with a `DONE` file and exit 0, `driver.py done`
(a re-review with `--errors-file <folder>/errors.tsv`, and `--disputes-file <folder>/disputes.tsv` when it exists); otherwise
`driver.py fail`. <folder>/run.json records exit, session id, turns and token usage (wave.py reports turns per unit from it).
Any failed unit, refused `done` (the unit is then failed with the refusal as its reason), usage limit or timeout stops the handing out: running units finish, then it exits 1. When the
queue is empty and nothing failed, --wave runs `wave.py --fs <fs> <args>`.
--step-loop (needs --wave) runs the whole step in one call: after each wave, when units are open in the driver (the sampled re-reviews,
reworks, settles and xrefs the wave created; read from driver/state.json: status queued, ready or running, gates excluded) it hands
them out, then runs wave.py again once the queue is empty; it ends when nothing is open or on a stop (failed unit, refused done, usage
limit, timeout, failed wave.py). One guard: when a queue drain ends (with --wave, in or out of --step-loop) with units still open, they are
blocked and the run stops `blocked by budget` (a step's units/hours spent), `pause` (concurrency 0), `question` (a raised question) or
`dependencies`, before wave.py runs. Each wave appends its own PROGRESS.md line (wave.py).
A unit whose line carries `packets_error` (the packet builder refused an anchor list, a column layout, duplicate keys) is not started: it
fails with that message, which names the list file and line, and the run stops as for any failed unit; triage.md repeats the message.
A worker unit (not a dispute `run` unit) needs <work>/run-facts.md (template: .claude/skills/corpus-unit/run-facts-template.md); without
it the run stops before starting the unit.
Prints one line: `dispatch: <d> done, <f> failed[, <w> wave(s)][, stopped: <reason>][; at budget: <step> (<n> waiting), ...][; <last wave.py line>][; <triage.py line>]`
(`<w> wave(s)` with --step-loop); when it stops, triage.py
writes <work>/triage.md (what failed, why, the command to run next). Details go to <work>/dispatch.log.
Exit 0 ok, 1 stopped, 2 bad input. Python 3.9+, stdlib only.
"""
import argparse
import glob
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK_CLAUDE = Path.home() / ".claude" / "skills" / "work-delegate" / "scripts" / "work_claude.py"
# Windows: no console window. A child started with this flag gets a hidden console, and everything it starts inherits that one.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# What the aliases of a brief or run plan mean for a worker. An installed CLI maps `sonnet` to the version it was built with, so the
# version is pinned here, once, for both accounts; a variable already set in the environment wins.
MODEL_ENV = {"ANTHROPIC_DEFAULT_SONNET_MODEL": "claude-sonnet-5-6", "ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-5-6"}
# A worker calls the model every few seconds and ends within minutes, so its cache needs no hour: a write kept for an hour costs 2x the
# input price, one kept for five minutes 1.25x. Read by Claude Code 2.1.242 and later; set in the environment, it wins.
CACHE_ENV = {"CLAUDE_CODE_PROMPT_CACHE_TTL": "5m"}
TOOLS = "Read Grep Glob Write Edit Bash PowerShell Skill"


def transcript_turns(sid):
    """assistant turns (distinct message ids) in the session's transcript on either account, or None"""
    for root in (Path.home() / ".claude" / "projects", Path.home() / ".claude-work" / "projects"):
        for f in glob.glob(str(root / "*" / f"{sid}.jsonl")):
            ids = set()
            for line in open(f, encoding="utf-8", errors="replace"):
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                m = d.get("message") or {}
                if d.get("type") == "assistant" and m.get("usage"):
                    ids.add(m.get("id"))
            return len(ids)
    return None


# The source cache's clones have no file contents of old commits: git would fetch them from upstream without this.
GIT_ENV = {"GIT_NO_LAZY_FETCH": "1"}


def worker_env():
    return {**MODEL_ENV, **CACHE_ENV, **os.environ, **GIT_ENV}


class Dispatch:
    def __init__(self, a):
        self.a, self.work = a, Path(a.work or f".corpus-work/{a.fs}")
        self.drv = [sys.executable, str(HERE / "driver.py"), "--fs", a.fs, "--work", str(self.work)]
        self.logf = self.work / "dispatch.log"
        self.running, self.done, self.failed, self.started, self.stop, self.nexted = {}, 0, 0, 0, None, False
        self.kinds = Path.cwd() / ".claude" / "skills" / "corpus-unit" / "kinds"   # shipped generic kind files (repository root)

    def log(self, text):
        with open(self.logf, "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")

    def driver(self, *args):
        p = subprocess.run(self.drv + list(args), creationflags=NO_WINDOW, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.log(f"driver {' '.join(args)} -> {p.returncode} {(p.stdout + p.stderr).strip()[:500]}")
        return p

    def command(self, u, prompt_file):
        model = u.get("model") or "sonnet"
        flags = ["--agent", u.get("agent") or "corpus-worker", "--strict-mcp-config", "--allowedTools", *TOOLS.split()]
        if self.a.runner == "command":     # any wrapper (and the tests): {prompt_file} {folder} {model} {unit} are filled in
            return [x.replace("{prompt_file}", str(prompt_file)).replace("{folder}", u["folder"]).replace("{model}", model)
                    .replace("{unit}", u["id"]) for x in shlex.split(self.a.command)]
        if self.a.runner == "work":
            return [sys.executable, str(WORK_CLAUDE), "run", "--cwd", os.getcwd(), "--model", model, "--permission-mode",
                    self.a.permission_mode, "--name", u["id"], "--timeout", str(self.a.timeout), "--limit", str(self.a.limit), "--prompt-file", str(prompt_file),
                    "--", *flags]
        return ["claude", "-p", prompt_file.read_text(encoding="utf-8"), "--model", model, "--permission-mode",
                self.a.permission_mode, "--output-format", "json", *flags]

    def launch(self, u):
        folder = Path(u["folder"])
        if u.get("run"):                       # a dispute unit: its set-open.py command is the whole unit
            if self.driver("start", u["id"]).returncode:
                return self.halt(f"start {u['id']} refused")
            p = subprocess.run(u["run"], shell=True, creationflags=NO_WINDOW, capture_output=True, text=True)
            self.log(f"run {u['id']}: {u['run']} -> {p.returncode}")
            return self.finish(u, 0 if p.returncode == 0 else p.returncode, {}, need_done_file=False)
        if not (self.work / "run-facts.md").is_file():   # every worker reads the run's facts first
            return self.halt(f"{self.work / 'run-facts.md'} is missing: copy .claude/skills/corpus-unit/run-facts-template.md there and fill it in")
        if u.get("packets_error"):             # the driver could not build the unit's packets: a worker would write blind, so it never runs
            why = u["packets_error"]
            self.driver("start", u["id"])
            self.driver("fail", u["id"], "--reason", why)
            self.failed += 1
            return self.halt(f"{u['id']} failed ({why[:200]})")
        brief = u.get("brief")
        dflt = self.work / "briefs" / f"{u['id'].split('/')[0]}-{u.get('kind')}.md"
        run_kind = self.work / "kinds" / f"{u.get('kind')}.md"   # a run's own kind for a fan-out the skill does not ship
        kind_file = self.kinds / f"{u.get('kind')}.md"
        if not brief and dflt.is_file():
            brief = str(dflt)
        if not brief and run_kind.is_file():
            brief = str(run_kind)
        if not brief and kind_file.is_file():
            brief = str(kind_file)
        if not brief:                          # never launch a worker without a brief
            why = f"no brief: write {dflt} (or add {kind_file}) and queue the unit again"
            self.driver("start", u["id"])
            self.driver("fail", u["id"], "--reason", why)
            self.failed += 1
            return self.halt(f"{u['id']} failed ({why})")
        if self.driver("start", u["id"]).returncode:
            return self.halt(f"start {u['id']} refused")
        pf = folder / "prompt.txt"
        line = {k: v for k, v in u.items() if k not in ("brief", "folder")}
        if (u.get("agent") or "corpus-worker") == "corpus-judge":   # its agent has no Skill tool
            head = f"Read your brief `{brief}` and carry it out exactly."
        else:
            head = (f"Invoke the corpus-unit skill first, then read your brief `{brief}` and carry it out exactly. "
                    "If the Skill tool is unavailable, Read `.claude/skills/corpus-unit/SKILL.md` instead.")
        pf.write_text(f"{head} Unit `{u['id']}`, folder `{folder}`.\n"
                      f"The driver's line for this unit (packets, records, batch, sample): {json.dumps(line)}\n", encoding="utf-8")
        out, err = open(folder / "run.out", "w", encoding="utf-8"), open(folder / "run.err", "w", encoding="utf-8")
        proc = subprocess.Popen(self.command(u, pf), stdout=out, stderr=err, stdin=subprocess.DEVNULL, env=worker_env(),
                                creationflags=NO_WINDOW)
        with open(folder / "pids", "a", encoding="utf-8") as fh:
            fh.write(f"{proc.pid}\n")
        self.running[u["id"]] = (u, proc, out, err, time.time())
        self.started += 1
        self.log(f"launched {u['id']} pid {proc.pid} model {u.get('model') or 'sonnet'}")

    def result(self, folder):
        """session id, turns and usage from the runner's output"""
        text = (folder / "run.out").read_text(encoding="utf-8", errors="replace")
        r = {}
        if self.a.runner == "work":
            for line in text.splitlines():
                if " RESULT " in line:
                    try:
                        r = json.loads(line.split(" RESULT ", 1)[1])
                    except ValueError:
                        pass
        else:
            try:
                r = json.loads(text)
            except ValueError:
                pass
        sid = r.get("session_id")
        turns = r.get("num_turns") or (transcript_turns(sid) if sid else None)
        return dict(session_id=sid, turns=turns, usage=r.get("usage"), status=r.get("status") or r.get("subtype"))

    def finish(self, u, code, info, need_done_file=True):
        folder = Path(u["folder"])
        (folder / "run.json").write_text(json.dumps(dict(exit=code, **info), indent=1), encoding="utf-8")
        if code == 0 and (not need_done_file or (folder / "DONE").is_file()):
            args = ["done", u["id"]]
            if u["kind"] == "re-review":
                args += ["--errors-file", str(folder / "errors.tsv")]
                if (folder / "disputes.tsv").is_file():
                    args += ["--disputes-file", str(folder / "disputes.tsv")]
            dp = self.driver(*args)
            if dp.returncode:                  # refused: fail the unit, so it is not left `running` to block later merges
                why = ((dp.stderr or dp.stdout or "").strip().splitlines() or ["done refused"])[-1][:300]
                self.driver("fail", u["id"], "--reason", f"done refused: {why}")
                self.failed += 1
                return self.halt(f"done {u['id']} refused ({why[:150]})")
            self.done += 1
        else:
            why = f"exit {code}" + ("" if (folder / "DONE").is_file() else ", no DONE") + (
                f", {info.get('status')}" if info.get("status") else "")
            self.driver("fail", u["id"], "--reason", why)
            self.failed += 1
            self.halt(f"{u['id']} failed ({why})")

    def halt(self, why):
        self.stop = self.stop or why
        self.log(f"stop: {why}")

    def poll(self):
        for uid, (u, proc, out, err, t0) in list(self.running.items()):
            code = proc.poll()
            if code is None and time.time() - t0 > self.a.timeout + 300:
                proc.kill()
                code = -9
            if code is None:
                continue
            out.close(); err.close()
            del self.running[uid]
            self.finish(u, code, self.result(Path(u["folder"])))

    def drain(self):
        """hand out and run units until nothing is running and nothing is ready; returns True when it stopped on a blocked state"""
        while True:
            handed = 0
            if not self.stop and (self.a.max_units is None or self.started < self.a.max_units):
                cap = [] if self.a.max_units is None else ["--max", str(self.a.max_units - self.started)]   # never hand out more than it may start
                p = self.driver("next", "--reclaim", *cap)   # units a dead or stopped run was handed come back after driver.RECLAIM_AFTER
                self.nexted = True
                if p.returncode:
                    self.halt("driver next refused")
                for line in p.stdout.splitlines():
                    if line.strip() and not self.stop and (self.a.max_units is None or self.started < self.a.max_units):
                        handed += 1
                        self.launch(json.loads(line))
            if not self.running and not handed:   # nothing running and nothing ready: done, blocked or stopped
                break
            if self.running:
                time.sleep(self.a.poll)
                self.poll()
        st = self.driver("status", "--short").stdout.splitlines()
        blocked = [l for l in st if l.startswith(("failed:", "questions:"))]
        if blocked and not self.stop:
            self.halt(blocked[0][:200])

    def state(self):
        try:
            return json.loads((self.work / "driver" / "state.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"units": {}}

    def wave_step(self):
        """the step named in --wave (`--step S`), or None"""
        a = shlex.split(self.a.wave or "")
        return a[a.index("--step") + 1] if "--step" in a[:-1] else None

    def open_units(self):
        """ids of the driver's open units of the wave's step (queued, ready, running; gates are scripts and excluded); units of other
        steps (a later step queued up front, waiting on this one) never hold this step's wave"""
        step = self.wave_step()
        return {u["id"] for u in self.state()["units"].values() if u["status"] in ("queued", "ready", "running") and u["kind"] != "gate"
                and (step is None or u["step"] == step)}

    def at_budget(self):
        """{step: open units} for the steps whose budget (units or hours) is spent: those units are never handed out until it is raised"""
        s, now, c, held = self.state(), time.time(), {}, {}
        for u in s["units"].values():
            if u.get("started") and u["kind"] != "gate" and not u.get("disputes_of"):
                x = c.setdefault(u["step"], [0, 0.0])
                x[0] += 1
                x[1] += ((u.get("ended") or now) - u["started"]) / 3600
        for u in s["units"].values():
            b = s.get("plan", {}).get("steps", {}).get(u["step"], {})
            n, h = c.get(u["step"], (0, 0.0))
            if u["status"] in ("queued", "ready") and u["kind"] != "gate" and not u.get("disputes_of") and (
                    (b.get("units") is not None and n >= b["units"]) or (b.get("hours") is not None and h >= b["hours"])):
                held[u["step"]] = held.get(u["step"], 0) + 1
        return held

    def blocked_reason(self):
        """why open units were not handed out after a drain: pause (concurrency 0), budget (a step's units or hours spent), question, or deps"""
        s = self.state()
        if s.get("concurrency") == 0:
            return "pause"
        if self.at_budget():
            return "budget"
        return "question" if s.get("questions") else "dependencies"

    def run_wave(self):
        w = subprocess.run(creationflags=NO_WINDOW, args=[sys.executable, str(HERE / "wave.py"), "--fs", self.a.fs, "--work", str(self.work),
                            *shlex.split(self.a.wave)], capture_output=True, text=True)
        line = (w.stdout.strip().splitlines() or ["wave.py printed nothing"])[-1]
        self.log(f"wave -> {w.returncode} {line}")
        if w.returncode:
            self.stop = "wave.py failed"
        return line

    def run(self):
        waves, wline = 0, None
        while True:
            self.drain()
            if self.stop or not self.a.wave:
                break
            if self.open_units():                  # the drain ended with units still open: budget, pause or question holds them
                self.stop = f"blocked by {self.blocked_reason()}"
                self.log(f"stop: {self.stop}")
                break
            wline = self.run_wave()
            waves += 1
            if self.stop or not self.a.step_loop:
                break
            if not self.open_units():              # else the next pass hands the open units out, or stops on the guard after drain()
                break
        held = self.at_budget()                # a failure elsewhere must not hide that queued units can never start
        if held and not self.stop:             # without --wave nothing else says so, and a caller would take exit 0 for progress
            self.stop = "blocked by budget"
        msg = (f"dispatch: {self.done} done, {self.failed} failed" + (f", {waves} wave(s)" if self.a.step_loop else "")
               + (f", stopped: {self.stop}" if self.stop else ""))
        if held:
            msg += "; at budget: " + ", ".join(f"{s} ({n} waiting)" for s, n in sorted(held.items()))
        if wline:
            msg += "; " + wline
        if self.stop:                          # what failed and what to run next, in one file (triage.py)
            t = subprocess.run(creationflags=NO_WINDOW, args=[sys.executable, str(HERE / "triage.py"), "--fs", self.a.fs, "--work", str(self.work)],
                               capture_output=True, text=True)
            if t.returncode == 0 and t.stdout.strip():
                msg += "; " + t.stdout.strip().splitlines()[-1]
        print(msg)
        return 1 if self.stop else 0

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--work")
    ap.add_argument("--runner", choices=["claude", "work", "command"], default="claude")
    ap.add_argument("--limit", type=float, default=0.95, help="with --runner work: stop a worker when a usage window reaches this")
    ap.add_argument("--command", help="with --runner command: the command line, with {prompt_file} {folder} {model} {unit}")
    ap.add_argument("--permission-mode", default="acceptEdits")
    ap.add_argument("--max-units", type=int)
    ap.add_argument("--poll", type=float, default=10)
    ap.add_argument("--timeout", type=int, default=7200, help="seconds a worker may run before it is killed")
    ap.add_argument("--wave", help="wave.py arguments to run when the queue is empty and nothing failed")
    ap.add_argument("--step-loop", action="store_true", help="with --wave: after each wave keep going while the wave left open units")
    a = ap.parse_args(argv)
    if a.runner == "command" and not a.command:
        print("error: --runner command needs --command", file=sys.stderr)
        return 2
    if a.step_loop and not a.wave:
        print("error: --step-loop needs --wave", file=sys.stderr)
        return 2
    if a.runner == "work" and not WORK_CLAUDE.is_file():
        print(f"error: {WORK_CLAUDE} not found", file=sys.stderr)
        return 2
    return Dispatch(a).run()


if __name__ == "__main__":
    sys.exit(main())

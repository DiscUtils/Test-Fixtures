#!/usr/bin/env python3
"""Run the driver's queue by script: hand out ready units, run each as a headless worker, record done or fail, close the wave.
No model session runs the loop (SI-104 item 4); an orchestrator session is needed only when this stops on an exception.

Usage, from the repository root:
    python tools/corpus/common/dispatch.py --fs <fs> [--work .corpus-work/<fs>] [--runner claude|work]
           [--permission-mode acceptEdits] [--max-units N] [--poll 10] [--timeout 7200]
           [--wave "--step S --into catalog/<fs>/cases.jsonl --message TEXT"]

Loop: `driver.py next`; every unit it hands out is started (`driver.py start`) and run as a headless worker:
  --runner claude  `claude -p <prompt> --agent corpus-worker --model <model> --strict-mcp-config --output-format json`
  --runner work    `work_claude.py run` on the work account (the work-delegate skill), with the same agent and flags
  --runner command --command "<line>"   any other wrapper; {prompt_file} {folder} {model} {unit} are filled in; its stdout is
                   read as `claude -p --output-format json` output when it parses
The prompt names the unit's brief and folder and passes the driver's JSON line (packets, records, batch, sample). Dispute units
(`run` in their line) run their set-open.py command instead. When a worker exits: with a `DONE` file and exit 0, `driver.py done`
(a re-review with `--errors-file <folder>/errors.tsv`, and `--disputes-file <folder>/disputes.tsv` when it exists); otherwise
`driver.py fail`. <folder>/run.json records exit, session id, turns and token usage (wave.py reports turns per unit from it).
Any failed unit, refused `done`, usage limit or timeout stops the handing out: running units finish, then it exits 1. When the
queue is empty and nothing failed, --wave runs `wave.py --fs <fs> <args>`.
Prints one line: `dispatch: <d> done, <f> failed[, stopped: <reason>][; <wave.py line>]`. Details go to <work>/dispatch.log.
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
TOOLS = "Read Grep Glob Write Edit Bash PowerShell"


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


class Dispatch:
    def __init__(self, a):
        self.a, self.work = a, Path(a.work or f".corpus-work/{a.fs}")
        self.drv = [sys.executable, str(HERE / "driver.py"), "--fs", a.fs, "--work", str(self.work)]
        self.logf = self.work / "dispatch.log"
        self.running, self.done, self.failed, self.started, self.stop = {}, 0, 0, 0, None

    def log(self, text):
        with open(self.logf, "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")

    def driver(self, *args):
        p = subprocess.run(self.drv + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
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
                    self.a.permission_mode, "--name", u["id"], "--timeout", str(self.a.timeout), "--prompt-file", str(prompt_file),
                    "--", *flags]
        return ["claude", "-p", prompt_file.read_text(encoding="utf-8"), "--model", model, "--permission-mode",
                self.a.permission_mode, "--output-format", "json", *flags]

    def launch(self, u):
        folder = Path(u["folder"])
        if u.get("run"):                       # a dispute unit: its set-open.py command is the whole unit
            if self.driver("start", u["id"]).returncode:
                return self.halt(f"start {u['id']} refused")
            p = subprocess.run(u["run"], shell=True, capture_output=True, text=True)
            self.log(f"run {u['id']}: {u['run']} -> {p.returncode}")
            return self.finish(u, 0 if p.returncode == 0 else p.returncode, {}, need_done_file=False)
        if self.driver("start", u["id"]).returncode:
            return self.halt(f"start {u['id']} refused")
        pf = folder / "prompt.txt"
        line = {k: v for k, v in u.items() if k not in ("brief", "folder")}
        pf.write_text(f"Read and carry out your brief `{u.get('brief')}` exactly. Unit `{u['id']}`, folder `{folder}`.\n"
                      f"The driver's line for this unit (packets, records, batch, sample): {json.dumps(line)}\n", encoding="utf-8")
        out, err = open(folder / "run.out", "w", encoding="utf-8"), open(folder / "run.err", "w", encoding="utf-8")
        proc = subprocess.Popen(self.command(u, pf), stdout=out, stderr=err, stdin=subprocess.DEVNULL)
        with open(folder / "pids", "a", encoding="utf-8") as fh:
            fh.write(f"{proc.pid}\n")
        self.running[u["id"]] = (u, proc, out, err, time.time())
        self.started += 1
        self.log(f"launched {u['id']} pid {proc.pid} model {u.get('model')}")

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
            if self.driver(*args).returncode:
                self.failed += 1
                return self.halt(f"done {u['id']} refused (see {self.logf})")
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

    def run(self):
        while True:
            handed = 0
            if not self.stop and (self.a.max_units is None or self.started < self.a.max_units):
                p = self.driver("next")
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
        msg = f"dispatch: {self.done} done, {self.failed} failed" + (f", stopped: {self.stop}" if self.stop else "")
        if not self.stop and self.a.wave:
            w = subprocess.run([sys.executable, str(HERE / "wave.py"), "--fs", self.a.fs, "--work", str(self.work),
                                *shlex.split(self.a.wave)], capture_output=True, text=True)
            msg += "; " + (w.stdout.strip().splitlines() or ["wave.py printed nothing"])[-1]
            if w.returncode:
                self.stop = "wave.py failed"
        print(msg)
        return 1 if self.stop else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--work")
    ap.add_argument("--runner", choices=["claude", "work", "command"], default="claude")
    ap.add_argument("--command", help="with --runner command: the command line, with {prompt_file} {folder} {model} {unit}")
    ap.add_argument("--permission-mode", default="acceptEdits")
    ap.add_argument("--max-units", type=int)
    ap.add_argument("--poll", type=float, default=10)
    ap.add_argument("--timeout", type=int, default=7200, help="seconds a worker may run before it is killed")
    ap.add_argument("--wave", help="wave.py arguments to run when the queue is empty and nothing failed")
    a = ap.parse_args(argv)
    if a.runner == "command" and not a.command:
        print("error: --runner command needs --command", file=sys.stderr)
        return 2
    if a.runner == "work" and not WORK_CLAUDE.is_file():
        print(f"error: {WORK_CLAUDE} not found", file=sys.stderr)
        return 2
    return Dispatch(a).run()


if __name__ == "__main__":
    sys.exit(main())

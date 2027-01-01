#!/usr/bin/env python3
"""What failed in a corpus run and what to do next, in one small file, so an orchestrator never opens dispatch.log, run.out,
log.md or gate output by hand after dispatch.py stops.

Usage, from the repository root:
    python tools/corpus/common/triage.py --fs <fs> [--work .corpus-work/<fs>] [--out FILE]

Reads <work>/driver/state.json (driver.py's state: failed units, their `reason`, gate results, questions, open disputes) and per
unit: for a gate, the failing command and the last 8 lines of its output from <work>/<step>/<gate unit>/gates.log (the driver
appends each gate command, its exit and the tail of its output there); for a worker unit, <folder>/run.json (exit, turns, stop
reason), the last 3 non-empty lines of <folder>/log.md, the final `result` text of <folder>/run.out (first 600 chars), and for a
refused fix scope the tail of <folder>/fix-scope.log. Nothing under the work folder is changed.
Writes <work>/triage.md (or --out): one section of at most ~15 lines per failed unit, gates included, ending with a `next:` line
that names the driver.py command to run, and one line per open question. Lines are cut at 200 characters.
Prints one line: `triage: <n> failure(s), <q> question(s): <path>`, or `triage: nothing failed` (nothing is written then).
Exit 0, or 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from driver import kind_file  # noqa: E402

CUT = 200
BRIEF = kind_file("repair").as_posix()      # its part `repair`


def cut(s):
    s = s.rstrip()
    return s if len(s) <= CUT else s[:CUT - 3] + "..."


def tail(path, n):
    try:
        lines = [l for l in Path(path).read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
    except OSError:
        return []
    return [cut(l) for l in lines[-n:]]


def gate_output(log, cmd, n=8):
    """the last n non-empty output lines of the last run of cmd in a gates.log (`$ cmd`, `exit N`, output)"""
    try:
        text = Path(log).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    at = text.rfind(f"$ {cmd}\n")
    if at < 0:
        return None
    body = text[at:].split("\n", 2)[2:]           # after the `$ cmd` and `exit N` lines
    body = body[0] if body else ""
    nxt = body.find("\n$ ")                       # the next command's block, when several gate commands ran
    if nxt >= 0:
        body = body[:nxt]
    return [cut(l) for l in body.splitlines() if l.strip()][-n:]


def run_result(path):
    """the `result` text of the last JSON object carrying one in run.out (claude -p output, or a work_claude RESULT line)"""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    best, cands = None, [text] + text.splitlines()
    for c in cands:
        i = c.find("{")
        while i >= 0:
            try:
                d = json.loads(c[i:])
            except ValueError:
                i = c.find("{", i + 1)
                continue
            if isinstance(d, dict) and isinstance(d.get("result"), str):
                best = d["result"]
            break
    return " ".join(best.split())[:600] if best else None


def command(fs, work, args):
    w = "" if work == f".corpus-work/{fs}" else f" --work {work}"
    return f"python tools/corpus/common/driver.py --fs {fs}{w} {args}"


def section(fs, work, u, units):
    uid, folder = u["id"], Path(work) / u["step"] / u["unit"]
    head = f"## {uid}"
    meta = f"kind {u['kind']}, step {u['step']}, model {u.get('model') or 'default'}"
    out = [head, meta]
    if u["kind"] == "gate":
        bad = next((g for g in u.get("gates") or [] if g.get("rc")), None)
        if u.get("reason"):
            out.append(cut(f"reason: {u['reason']}"))
        if bad:
            out.append(cut(f"failing gate command (exit {bad['rc']}): {bad['cmd']}"))
            lines = gate_output(folder / "gates.log", bad["cmd"])
            out.append("output (last lines of gates.log):" if lines else f"output: not found in {folder / 'gates.log'}")
            out += ["  " + l for l in lines or []]
        else:
            out.append(f"no gate command result recorded (gate left running, or no gate commands); see {folder / 'gates.log'}")
        out.append("next: fix the output " + cut(u.get("out", "")) + ", then " + command(fs, work, f"retry-gate {uid}"))
        return out
    out.append(cut(f"reason: {u.get('reason') or 'none recorded'}"))
    rj = {}
    try:
        rj = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if rj:
        out.append(f"run.json: exit {rj.get('exit')}, turns {rj.get('turns')}, stop reason {rj.get('status')}")
    else:
        out.append("run.json: none (the worker never ran, or its runner died)")
    lg = tail(folder / "log.md", 3)
    if lg:
        out.append("log.md:")
        out += ["  " + l for l in lg]
    res = run_result(folder / "run.out")
    if res:
        out.append("worker result: " + res)       # 600 chars, the one line not cut at 200
    pe = re.search(r"packets\.py: (.*)", u.get("reason") or "")
    if pe:                                    # the packet builder refused a list: the unit never ran
        out.append("packet error: " + " ".join(pe.group(1).split())[:600])
        lf = re.search(r"((?:[A-Za-z]:)?[^\s:'\"]+\.\w+):(\d+)", pe.group(1)) or re.search(r"((?:[A-Za-z]:)?[^\s:'\"]+\.\w+)", pe.group(1))
        if lf:
            out.append("list file at fault: " + lf.group(0))
    scope = "check-fix-scope" in (u.get("reason") or "")
    if scope:
        sl = tail(folder / "fix-scope.log", 4)
        out.append("fix-scope.log (IDs changed outside the list):" if sl else f"fix-scope.log: none in {folder}")
        out += ["  " + l for l in sl]
    why = " ".join([u.get("reason") or "", str(rj.get("status") or ""), json.dumps(res or "")]).lower()
    if pe:
        nxt = "fix the list file named above (regenerate it with its extract script), then " + command(fs, work, f"requeue {uid}")
    elif scope:
        nxt = command(fs, work, f"requeue {uid} --brief {BRIEF}")
    elif "no brief" in why:
        nxt = "write the brief named in the reason, then " + command(fs, work, f"requeue {uid}")
    elif u.get("agent") == "corpus-judge":
        nxt = command(fs, work, f"requeue {uid}")      # a judge reruns as a judge, on its own model; never a Sonnet repair
    elif not rj or any(w in why for w in ("usage limit", "limit reached", "rate limit", "timeout", "timed out", "overloaded")) or rj.get("exit") in (-9, 124):
        nxt = command(fs, work, f"requeue {uid}")
    else:
        nxt = command(fs, work, f"requeue {uid} --brief {BRIEF} --model sonnet")
    out.append("next: " + nxt)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--work")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    work = (a.work or f".corpus-work/{a.fs}").replace("\\", "/")
    state = Path(work) / "driver" / "state.json"
    try:
        s = json.loads(state.read_text(encoding="utf-8"))
        units = s["units"]
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {state}: {e}", file=sys.stderr)
        return 2
    failed = sorted((u for u in units.values() if u.get("status") == "failed"), key=lambda u: u.get("ended") or u.get("created") or 0)
    qs = s.get("questions") or []
    if not failed and not qs:
        print("triage: nothing failed")
        return 0
    path = Path(a.out) if a.out else Path(work) / "triage.md"
    lines = [f"# Triage: {len(failed)} failure(s), {len(qs)} question(s)", ""]
    for u in failed:
        lines += section(a.fs, work, u, units) + [""]
    if qs:
        lines.append("## Open questions")
        lines += [cut(f"Q{q.get('id')} ({q.get('unit')}): {' '.join(str(q.get('text')).split())}") for q in qs]
    op = sum(len(o.get("ids", [])) for o in s.get("open") or [])
    if op:
        lines.append(f"{op} open dispute(s) in the output records; `driver.py status` lists them")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"triage: {len(failed)} failure(s), {len(qs)} question(s): {path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

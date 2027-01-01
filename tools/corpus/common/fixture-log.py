#!/usr/bin/env python3
"""The build logger of a fixture (fixture.md section 5): appends what was done to <slug>.build.json, so the record shows every action.

Usage:
    fixture-log.py [--record FILE] run [--case ID]... -- COMMAND [ARGS...]   run the command (its output passes through), then log
                                                                              timestamp (start), on, argv, exit, ended and the
                                                                              cases it introduces (--case); exits with the
                                                                              command's exit code
    fixture-log.py [--record FILE] start [--case ID]... [--name N] [--output FILE] -- COMMAND [ARGS...]
                                                                              start a process that runs across other entries (a
                                                                              FUSE mount, a VM) in the background, its output to
                                                                              FILE; log timestamp (start), name, argv, pid and the
                                                                              cases it introduces
    fixture-log.py [--record FILE] stop [--name N] [--kill] [--timeout S]      wait for that process to end (after the logged step
                                                                              that ends it, an unmount), or end it with --kill;
                                                                              log its exit code and when it ended
    fixture-log.py [--record FILE] note [--case ID]... "TEXT"|--stdin         log free text: a manual or GUI action, or a step the
                                                                              commands do not show (work moving to another machine)
    fixture-log.py [--record FILE] merge OTHER.build.json...                  bring the other records' log entries in, sorted by
                                                                              timestamp, duplicates dropped (a VM's partial record)
Every command takes [--on ROLE]; `run` also [--shell SHELL]. `--case ID` tags the entry with a case it aims to make: the entry's
`cases_introduced`, left out when there is none.

Paths: no entry holds a path of the machine that built the fixture. The build scripts give the logger the real prefixes in
FIXTURE_LOG_REPO, FIXTURE_LOG_WORK, FIXTURE_LOG_MOUNT and FIXTURE_LOG_TOOLS, and it writes them as the placeholders $REPO, $WORK,
$MOUNT and $TOOLS (fixture.md "Placeholders") in argv and note text; a program found on PATH (argv[0], or the command after `env`
assignments) is written by its bare name (`python3`, not `/usr/bin/python3`). replay.py puts real paths back. An argument that is not
valid UTF-8 is display text in argv (U+FFFD for what cannot be decoded), and its bytes are in the entry's `argv_raw`:
{"<index in argv>": "<hex>"} (fixturelib.entry_argv gives the arguments as they ran).

The record is --record FILE, else the environment variable FIXTURE_LOG. When it does not exist it is created as
{"$schema": "<the build record schema>", "log": []}: a VM's partial record, which is not schema-complete (lint-fixture.py says so
when it is the record of a real fixture). Times are UTC ISO 8601 with milliseconds and Z. Every entry says `on` which machine role
ran it, never a machine name: --on ROLE, else $FIXTURE_LOG_ON, else linux-host (windows-host on Windows); the build VM's logger runs
with --on build-vm. `run --shell powershell` marks a cmdlet logged as argv. The record is written atomically (a temporary file, then
a replace) as 2-space-indented JSON. Entry shapes are those of schemas/fixture-build-5.schema.json $defs/logEntry; fixture-log.ps1
writes the same, so `merge` works across the two. The logger does not validate the record: the process that builds the fixture
validates it once, at its end. Standalone: it needs only Python 3.9+ and the standard library, so
this one file can be copied to a VM.

`start` runs the command under a small watcher (this script again, detached) that records its pid, then its exit code and end time,
in `.<record name>.<name>.proc.json` next to the record; `stop` reads that file, logs the `stop` entry and deletes it. The name
(default: the command's file name without extension) tells two background processes apart; one name runs once at a time. `stop`
waits --timeout seconds (default 30), then ends the process itself and logs `"killed": true`.

Exit codes: `run` and `stop` return the command's exit code (`run` 127 when it cannot be started; `stop --kill` 0 once the process
is ended); the other commands return 0, or 2 when they could not do it (unreadable record, unknown case ID, a name already started
or never started). The log holds no image hashes: the final hashes are in the manifest, and replay.py checks that the log is
complete (its rebuild tallies the same as the fixture).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

CASE_ID_RE = re.compile(r"^[A-Z0-9]+(-[A-Z0-9]+)*-[0-9]{3,}$")
SCHEMA_ID = "../../schemas/fixture-build-5.schema.json"
PLACEHOLDERS = ("REPO", "WORK", "MOUNT", "TOOLS")   # $NAME; FIXTURE_LOG_<NAME> gives its value (fixturelib.PLACEHOLDERS)
ROLE_RE = re.compile(r"^[a-z][a-z0-9-]*$")
TIME_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$")


class Fatal(Exception):
    pass


def now():
    t = datetime.datetime.now(datetime.timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"


def time_key(s):
    m = TIME_RE.match(s) if isinstance(s, str) else None
    if not m:
        return 0.0
    y, mo, d, h, mi, sec = (int(m.group(i)) for i in range(1, 7))
    base = datetime.datetime(y, mo, d, h, mi, sec, tzinfo=datetime.timezone.utc).timestamp()
    frac = float("0." + m.group(7)) if m.group(7) else 0.0
    off = 0
    if m.group(8) != "Z":
        off = (1 if m.group(8)[0] == "+" else -1) * (int(m.group(8)[1:3]) * 3600 + int(m.group(8)[4:6]) * 60)
    return base + frac - off


def load(path):
    p = Path(path)
    if not p.exists():
        return {"$schema": SCHEMA_ID, "log": []}
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise Fatal(f"cannot read record {p}: {e}")
    if not isinstance(rec, dict) or not isinstance(rec.get("log", []), list):
        raise Fatal(f"{p} is not a build record (an object with a log list)")
    rec.setdefault("log", [])
    return rec


def save(path, rec):
    p = Path(path)
    tmp = Path(str(p) + ".tmp")
    tmp.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for _ in range(50):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.1)
    raise Fatal(f"cannot replace {p}: still open in another process")


def placeholder_values():
    """[(name, value)] of the placeholders the environment sets, the longest value first."""
    out = []
    for n in PLACEHOLDERS:
        v = os.environ.get(f"FIXTURE_LOG_{n}", "").rstrip("/\\")
        if v:
            out.append((n, v))
    return sorted(out, key=lambda x: -len(x[1]))


def to_placeholders(text, values=None):
    """`text` with each placeholder's value, where a path starts with it, written as $NAME."""
    for name, value in (placeholder_values() if values is None else values):
        text = re.sub(re.escape(value) + r"(?=[/\\]|$|[^\w.-])", lambda m, n=name: "$" + n, text)
    return text


def bare(path):
    """A program's bare name when `path` is where PATH finds it, else `path`."""
    if not os.path.isabs(path):
        return path
    found = shutil.which(os.path.basename(path))
    try:
        return os.path.basename(path) if found and os.path.samefile(found, path) else path
    except OSError:
        return path


def logged_argv(argv, values=None):
    """argv as the log records it: the program on PATH by its bare name, every path prefix as its placeholder."""
    argv = [str(a) for a in argv]
    i = 1 if argv and argv[0] == "env" else 0
    while i and i < len(argv) and "=" in argv[i] and not argv[i].startswith("-"):
        i += 1
    if argv:
        argv[0] = bare(argv[0])
    if 0 < i < len(argv):
        argv[i] = bare(argv[i])
    values = placeholder_values() if values is None else values
    return [to_placeholders(a, values) for a in argv]


def display(text):
    """`text` with U+FFFD for bytes that are not UTF-8 (Python has them as surrogate escapes)."""
    return text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def argv_keys(command):
    """The entry's {"argv"}, and {"argv_raw"} when an argument is not valid UTF-8."""
    argv = logged_argv(command)
    raw = {str(i): a.encode("utf-8", "surrogateescape").hex() for i, a in enumerate(argv) if display(a) != a}
    return {"argv": [display(a) for a in argv], **({"argv_raw": raw} if raw else {})}


def tagged(entry, cases):
    """The entry with `cases_introduced` when it introduces any."""
    if cases:
        entry["cases_introduced"] = list(cases)
    return entry


def check_cases(cases):
    for c in cases:
        if not CASE_ID_RE.match(c):
            raise Fatal(f"not a case ID: {c!r}")


def append(path, entry):
    rec = load(path)  # read after the command ran, so a record changed meanwhile is not overwritten
    rec["log"].append(entry)
    save(path, rec)


def cmd_run(a, command):
    if not command:
        raise Fatal("run needs a command after --")
    check_cases(a.case)
    t = now()
    try:
        rc = subprocess.run(command).returncode
    except OSError as e:
        print(f"fixture-log: cannot start {command[0]!r}: {e}", file=sys.stderr)
        rc = 127
    end = now()
    entry = {"timestamp": t, "on": a.on, "kind": "run"}
    if a.shell:
        entry["shell"] = a.shell
    entry.update(**argv_keys(command), exit=rc, ended=end)
    append(a.record, tagged(entry, a.case))
    return rc if rc >= 0 else 128 - rc


def proc_file(record, name):
    p = Path(record)
    return p.resolve().parent / f".{p.name}.{name}.proc.json"


def read_proc(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def write_proc(path, data):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    for _ in range(50):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05)


START_WAIT = 120   # seconds `start` gives its watcher: on a host at full load python alone can take over 10


def cmd_watch(a, command):
    """The detached watcher of `start`: runs the command, records its pid, then its exit code and end time."""
    state = Path(a.state)
    if not state.exists():   # `start` gave up waiting and reported a failure: a command run now would be in no log
        return 1
    out = open(a.output, "ab") if a.output else subprocess.DEVNULL
    try:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT if a.output else out)
    except OSError as e:
        write_proc(state, {"pid": None, "exit": 127, "end": now(), "error": str(e)})
        return 127
    if not state.exists():
        child.kill()
        return 1
    write_proc(state, {"pid": child.pid})
    rc = child.wait()
    write_proc(state, {"pid": child.pid, "exit": rc, "end": now()})
    return 0


def cmd_start(a, command):
    if not command:
        raise Fatal("start needs a command after --")
    check_cases(a.case)
    name = a.name or Path(command[0]).stem
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise Fatal(f"not a usable name: {name!r} (give --name)")
    state = proc_file(a.record, name)
    if state.exists():
        raise Fatal(f"{name!r} is already started ({state.name}); stop it first")
    write_proc(state, {})
    t = now()
    watcher = [sys.executable, str(Path(__file__).resolve()), "--record", str(a.record), "_watch", "--state", str(state)]
    if a.output:
        watcher += ["--output", str(Path(a.output).resolve())]
    kw = {"start_new_session": True} if os.name != "nt" else {
        "creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}   # a hidden console, which the command inherits: with none, it would open a window
    watch = subprocess.Popen(watcher + ["--"] + command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             close_fds=True, **kw)
    deadline = time.time() + START_WAIT
    info = {}
    while time.time() < deadline:
        info = read_proc(state) or {}
        if "pid" in info:
            break
        if watch.poll() is not None:   # it ended: its last word is in the state file, or it has none
            info = read_proc(state) or {}
            break
        time.sleep(0.05)
    if "pid" not in info:
        state.unlink(missing_ok=True)
        raise Fatal(f"the watcher of {name!r} did not start")
    if info["pid"] is None:
        state.unlink(missing_ok=True)
        append(a.record, tagged({"timestamp": t, "on": a.on, "kind": "run", **argv_keys(command), "exit": 127,
                                 "ended": info["end"]}, a.case))
        print(f"fixture-log: cannot start {command[0]!r}: {info.get('error')}")
        return 127
    append(a.record, tagged({"timestamp": t, "on": a.on, "kind": "start", "name": name, **argv_keys(command),
                             "pid": info["pid"]}, a.case))
    print(f"fixture-log: started {name} (pid {info['pid']}), logged in {a.record}")
    return 0


def cmd_stop(a):
    rec = Path(a.record)
    prefix = f".{rec.name}."
    names = [a.name] if a.name else [p.name[len(prefix):-len(".proc.json")]
                                       for p in rec.resolve().parent.glob(prefix + "*.proc.json")]
    if len(names) != 1:
        raise Fatal("no started process to stop" if not names else f"several started ({', '.join(sorted(names))}): give --name")
    name = names[0]
    state = proc_file(a.record, name)
    info = read_proc(state)
    if info is None or "pid" not in info:
        raise Fatal(f"{name!r} was not started")
    t = now()
    killed = False

    def end_it():
        try:
            os.kill(info["pid"], signal.SIGTERM)
        except OSError:
            pass

    def wait(seconds):
        nonlocal info
        deadline = time.time() + seconds
        while "exit" not in info and time.time() < deadline:
            time.sleep(0.1)
            info = read_proc(state) or info

    if a.kill and "exit" not in info:
        end_it()
        killed = True
    wait(a.timeout)
    if "exit" not in info:
        end_it()
        killed = True
        wait(10)
    rc = info.get("exit")
    entry = {"timestamp": t, "on": a.on, "kind": "stop", "name": name, "exit": rc if isinstance(rc, int) else -1,
             "ended": info.get("end") or now()}
    if killed:
        entry["killed"] = True
    append(a.record, entry)
    state.unlink(missing_ok=True)
    print(f"fixture-log: stopped {name}: exit {entry['exit']}{' (killed)' if killed else ''}, logged in {a.record}")
    if a.kill:
        return 0
    return entry["exit"] if 0 <= entry["exit"] < 256 else 1


def cmd_note(a):
    check_cases(a.case)
    if a.stdin:
        if a.text is not None:
            raise Fatal("note: a text or --stdin, not both")
        a.text = sys.stdin.buffer.read().decode("utf-8", "surrogateescape")
    if not (a.text or "").strip():
        raise Fatal("note text is empty")
    append(a.record, tagged({"timestamp": now(), "on": a.on, "kind": "note", "text": display(to_placeholders(a.text))}, a.case))
    print(f"fixture-log: note logged in {a.record}")
    return 0


def cmd_merge(a):
    rec = load(a.record)
    entries = list(rec["log"])
    before = len(entries)
    for other in a.others:
        if not Path(other).exists():
            raise Fatal(f"not found: {other}")
        o = load(other)
        entries += o["log"]
    seen, uniq = set(), []
    for e in entries:
        k = json.dumps(e, sort_keys=True, ensure_ascii=False)
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    ordered = sorted(enumerate(uniq), key=lambda ie: (time_key(ie[1].get("timestamp")), ie[0]))
    rec["log"] = [e for _, e in ordered]
    save(a.record, rec)
    print(f"fixture-log: merged {len(a.others)} record(s) into {a.record}: {len(rec['log'])} entries "
          f"({len(entries) - len(uniq)} duplicate(s) dropped, {len(uniq) - before} new)")
    return 0


def main():
    argv = sys.argv[1:]
    command = None
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--record", default=argparse.SUPPRESS, help="the .build.json (default: $FIXTURE_LOG)")
    common.add_argument("--on", default=argparse.SUPPRESS, metavar="ROLE",
                        help="the machine role that runs the entries: linux-host, build-vm, windows-host, hyperv-vm, remote "
                             "(default: $FIXTURE_LOG_ON, else linux-host, windows-host on Windows)")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, parents=[common])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run", parents=[common])
    p.add_argument("--case", action="append", default=[], metavar="ID")
    p.add_argument("--shell", help="the shell that runs the command when it is not a plain process (powershell)")
    p = sub.add_parser("start", parents=[common])
    p.add_argument("--case", action="append", default=[], metavar="ID")
    p.add_argument("--name")
    p.add_argument("--output")
    p = sub.add_parser("stop", parents=[common])
    p.add_argument("--name")
    p.add_argument("--kill", action="store_true")
    p.add_argument("--timeout", type=float, default=30.0)
    p = sub.add_parser("_watch", parents=[common])
    p.add_argument("--state", required=True)
    p.add_argument("--output")
    p = sub.add_parser("note", parents=[common])
    p.add_argument("--case", action="append", default=[], metavar="ID")
    p.add_argument("text", nargs="?")
    p.add_argument("--stdin", action="store_true", help="read the text from stdin (a text too long for one argument)")
    p = sub.add_parser("merge", parents=[common])
    p.add_argument("others", nargs="+")
    a = ap.parse_args(argv)
    a.record = getattr(a, "record", None) or os.environ.get("FIXTURE_LOG")
    a.on = getattr(a, "on", None) or os.environ.get("FIXTURE_LOG_ON") or ("windows-host" if os.name == "nt" else "linux-host")
    a.shell = getattr(a, "shell", None)
    try:
        if not a.record:
            raise Fatal("no record: give --record FILE or set FIXTURE_LOG")
        if not ROLE_RE.match(a.on) or (a.shell is not None and not ROLE_RE.match(a.shell)):
            raise Fatal(f"--on and --shell take a lowercase role word, got {a.on!r} {a.shell!r}")
        if a.cmd not in ("run", "start", "_watch") and command:
            raise Fatal("`--` only goes with run and start")
        if a.cmd == "run":
            return cmd_run(a, command)
        if a.cmd == "start":
            return cmd_start(a, command)
        if a.cmd == "_watch":
            return cmd_watch(a, command)
        return {"stop": cmd_stop, "note": cmd_note, "merge": cmd_merge}[a.cmd](a)
    except Fatal as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

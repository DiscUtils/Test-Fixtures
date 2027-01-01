"""VM steps on a 2.6 kernel, whose VM cannot run vmjob.py (no current userspace starts there): one job of old-vm.sh (skill
corpus-host-setup, "Kernel steps on a 2.6 kernel") per boot, built from the steps and logged as if vmjob.py had run them.

A step is one operation of the job, as an argv: `["fill", "$MOUNT/cases/X/subject", "5000", "a"]`. `mount` (the usual form, `-o
remount,...` too) and `umount` are written as for every VM step. What the job has no operation for ($CONTENT, $FSOP, a program) is an
error before the VM boots; oldjob.c, beside old-vm.sh, is the one list of the operations.

The log gets the old-vm.sh call and, from the job's results, one `build-vm` entry per operation, so the build record reads like any
other and replay.py makes the same job from the entries (boot)."""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envlib as el  # noqa: E402
import formats  # noqa: E402
sys.path.insert(0, str(el.COMMON))
import fixturelib as fl  # noqa: E402

OLD_VM = Path(os.environ.get("CORPUS_OLD_VM", el.REPO / ".claude" / "skills" / "corpus-host-setup" / "scripts" / "old-vm.sh"))
MOUNT = "/m"
TIMEOUT = 600   # seconds a job may take
CRASH = {"poweroff": [], "shutdown": [["shutdown", "$MOUNT", "nologflush"]], "shutdown-logflush": [["shutdown", "$MOUNT", "logflush"]]}


def needed(kernel):
    """True when the kernel (a version or a kernel folder's label) boots through old-vm.sh."""
    return str(kernel).startswith("2.6.")


def operations():
    """{operation: the numbers of arguments it takes}, from oldjob.c."""
    src = OLD_VM.with_name("oldjob.c")
    if not OLD_VM.is_file() or not src.is_file():
        raise el.Fatal(f"a 2.6 kernel needs {OLD_VM} and oldjob.c beside it (skill corpus-host-setup)")
    out = {"shutdown": {1, 2}, "poweroff": {0}}
    for name, n in re.findall(r'\bOP\("(\w+)", (\d+)\)', src.read_text(encoding="utf-8")):
        out.setdefault(name, set()).add(int(n))
    return out


def job_line(argv, ops):
    """The job's line for one step; el.Fatal when the job cannot do it."""
    argv = [str(a) for a in argv]
    shown = " ".join(argv)[:160]
    bad = lambda why: el.Fatal(f"a step on a 2.6 kernel: {why}: {shown}")  # noqa: E731
    if argv[:1] == ["mount"]:
        rest, opts, mtype = [], [], None
        it = iter(argv[1:])
        for a in it:
            if a == "-o":
                opts += [o for o in next(it, "").split(",") if o]
            elif a == "-t":
                mtype = next(it, None)
            else:
                rest.append(a)
        again = "remount" in opts
        opts = ",".join(o for o in opts if o != "remount") or "-"
        if again and rest[-1:] == ["$MOUNT"]:
            argv = ["remount", "$MOUNT", opts]
        elif len(rest) == 2 and mtype and not rest[0].startswith("-"):
            argv = ["mount", *rest, mtype, opts]
        else:
            raise bad("only `mount -t TYPE [-o OPTIONS] $DEV $MOUNT` and `mount -o remount,... $MOUNT`")
    elif argv[0] not in ops:
        raise bad(f"no operation {argv[0]!r} (there are {', '.join(sorted(ops))})")
    if len(argv) - 1 not in ops[argv[0]]:
        raise bad(f"{argv[0]} takes {' or '.join(map(str, sorted(ops[argv[0]])))} argument(s)")
    out = []
    for a in argv:
        if not a or re.search(r"[\s#\ud800-\udfff]|@D\d", a):
            raise bad(f"the word {a!r} (no blank, `#`, @D<n> or byte that is not UTF-8 in a word, none empty)")
        a = re.sub(r"^\$DEV(\d*)$", lambda m: f"@D{int(m.group(1) or 0) + 1}", a)
        a = re.sub(r"^/dev/[hv]d([a-d])$", lambda m: f"@D{ord(m.group(1)) - 96}", a)   # as the log has it
        out.append(a.replace("$MOUNT", MOUNT))
    if "$DEV" in " ".join(out) or len(" ".join(out)) > 1000:
        raise bad("a $DEV inside a word, or a line above 1000 characters")
    return " ".join(out)


def steps_of(steps, opts, mtype, seed):
    """[{"case", "argv"}] of a boot: the volume opened, the design's `steps`, then sync and unmount or the crash step's end."""
    mtype = mtype or el.FMT.MOUNT_TYPE
    opened = [{"argv": a} for a in el.FMT.open_commands("$DEV", "$MOUNT", mtype, opts)]
    out, crash = [], None
    for s in steps:
        if "crash" in s:
            if s["crash"] not in CRASH or s.get("during_verity"):
                raise el.Fatal(f"crash step {s['crash']!r} on a 2.6 kernel: one of {', '.join(CRASH)}")
            crash = [{"case": s.get("case") or [], "argv": a} for a in CRASH[s["crash"]] + [["poweroff"]]]
            continue
        argv = [str(a).replace("$MNT", "$MOUNT").replace("$SEED", seed) for a in formats.case_steps(el.FMT, s["argv"], mtype)]
        if argv[0] in ("poweroff", "shutdown"):
            raise el.Fatal(f"{argv[0]} is a crash step: {{\"crash\": \"poweroff\"}}, or shutdown, shutdown-logflush")
        out.append({"case": s.get("case") or [], "argv": argv})
    return opened + out + (crash or [{"argv": ["sync"]}, *({"argv": a} for a in el.FMT.close_commands("$DEV", "$MOUNT"))])


def boot(disk, steps, kernel, work, label, record=None, case=()):
    """Run `steps` (steps_of's, or a log's entries) in one boot of `kernel` (the kernel folder's label) on `disk` and its sibling
    files; {"uname", "dmesg"}. With `record` the call and the operations are logged. el.Fatal when one fails or the VM ends first."""
    ops = operations()
    lines = [job_line(s["argv"], ops) for s in steps]
    work = Path(work)
    job, out = work / f"{label}.oldjob", work / f"{label}.old"
    job.write_text("".join(x + "\n" for x in lines), encoding="utf-8", newline="\n")
    if fl.SECTOR != 512 or fl.KERNEL_WORDS:
        raise el.Fatal("old-vm.sh takes neither another sector size than 512 nor more kernel words")
    disks = [disk, *el.sibling_disks(disk)]
    if len(disks) > 4:
        raise el.Fatal("a 2.6 kernel's VM takes four disks at most")
    argv = [str(a) for a in ("sh", OLD_VM, "--kernel", kernel, "--timeout", TIMEOUT, "--job", job, "--out", out, *disks)]
    if record:
        rc, said = el.log(record, *argv, case=case, check=False, output=True)
        said = "\n".join(said)
    else:
        r = subprocess.run(argv, capture_output=True, text=True, errors="replace")
        rc, said = r.returncode, r.stdout + r.stderr
    read = lambda name: (out / name).read_text(encoding="utf-8", errors="replace").splitlines() if (out / name).is_file() else []  # noqa: E731
    results = [x.split("\t") for x in read("results.tsv")]
    dmesg = read("kernel.log")
    (work / f"{label}.dmesg.log").write_text("\n".join(dmesg) + "\n", encoding="utf-8")
    if rc != 0:
        last = next((x for x in reversed(results) if len(x) > 3 and x[3] != "0"), None)
        why = f"operation {last[0]} `{' '.join(last[1:3])}`: {' '.join(last[4:]) or 'errno ' + last[3]}" if last else said.strip()[-300:]
        line = el.kernel_crash("\n".join(dmesg))
        if line:
            raise el.crashed(line, f"the job on kernel {kernel} ({why})")
        raise el.Fatal(f"the job on kernel {kernel} failed (old-vm.sh exit {rc}): {why}{el.space_mark(why)}")
    if [x[:1] + x[3:4] for x in results] != [[str(n), "0"] for n in range(1, len(lines) + 1)]:
        raise el.Fatal(f"old-vm.sh gave {len(results)} result(s) for a job of {len(lines)} operation(s) and exit 0: {out}")
    uname = next((m.group(1) for m in (re.search(r"Linux version (\S+)", x) for x in dmesg) if m), None)
    if uname is None:
        raise el.Fatal(f"old-vm.sh left no kernel log that names the kernel: {out}")
    if record:
        log_results(record, steps, results, work / f"{label}.build.json")
    return {"uname": uname, "dmesg": dmesg}


def log_results(record, steps, results, part):
    """Merge one `build-vm` entry per operation into the record, after the mark that starts a boot (replay.recipe). The VM keeps no
    times: the entries end at the time they are written, a millisecond apart, so they sort after the call and before the next step."""
    bus = next((m.group(1) for m in (re.match(r"([hv]d)a\b", x[2]) for x in results if x[1] == "mount") if m), "vd")
    end = datetime.now(timezone.utc) - timedelta(milliseconds=len(steps) + 1)
    at = lambda n: (end + timedelta(milliseconds=n)).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"  # noqa: E731
    log = [{"timestamp": at(0), "on": "build-vm", "kind": "note",
            "text": f"{fl.OPEN_MARK}the volume is opened by the next command (a job of old-vm.sh: the times of its entries are those of "
                    "writing its results down)"}]
    for n, s in enumerate(steps, 1):
        argv = [re.sub(r"^\$DEV(\d*)$", lambda m: f"/dev/{bus}{chr(97 + int(m.group(1) or 0))}", str(a)) for a in s["argv"]]
        log.append({"timestamp": at(n), "on": "build-vm", "kind": "run", "argv": argv, "exit": 0, "ended": at(n),
                    **({"cases_introduced": list(s["case"])} if s.get("case") else {})})
    part.write_text(json.dumps({"$schema": json.loads(Path(record).read_text(encoding="utf-8"))["$schema"], "log": log}, indent=2) + "\n",
                    encoding="utf-8")
    el.merge_record(record, part)

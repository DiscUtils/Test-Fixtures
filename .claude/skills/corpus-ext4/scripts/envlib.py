"""Shared helpers of ext4's prepare, build and observe scripts: the pinned environment (/opt/corpus/env.tsv, set up by the
corpus-ext4-setup skill), the build VM call (vm-run.sh with vmjob.py inside), the logger, and the fixture's paths.
Runs in WSL as root. Python 3.9+, standard library only. Not run by itself.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # .claude/skills/corpus-ext4/scripts
# the repository: the nearest folder above with tools/corpus/common (so a staged copy of these scripts runs as well)
REPO = next((p for p in HERE.parents if (p / "tools" / "corpus" / "common").is_dir()), HERE.parents[3])
COMMON = REPO / "tools" / "corpus" / "common"
TRIGGERS = REPO / "catalog" / "ext4" / "triggers"   # case data: one <CASE-ID>.sh per case
PROOFS = REPO / "catalog" / "ext4" / "proofs"
LOGGER = COMMON / "fixture-log.py"
CONTENT = COMMON / "content.py"
VMJOB = HERE / "vmjob.py"
ENV_TSV = Path(os.environ.get("CORPUS_ENV", "/opt/corpus/env.tsv"))
TOOLS = ENV_TSV.parent                          # the pinned tools' install root: $TOOLS in a log
VM_RUN = os.environ.get("CORPUS_VM_RUN", str(TOOLS / "vm" / "vm-run.sh"))
OLDVM = os.environ.get("CORPUS_OLDVM", str(TOOLS / "vm" / "oldvm.sh"))   # the initramfs route of a 2.x kernel (build.py $OLDVM)
MARK = "@@CORPUS-RESULT@@ "
WORK = None   # the fixture's scratch folder of the running build ($WORK in its log); prepare sets it

# The format time is pinned: mke2fs runs with E2FSPROGS_FAKE_TIME (e2fsprogs lib/ext2fs/initialize.c:133-135 sets fs->now from
# it; s_mkfs_time and s_lastcheck follow, initialize.c:227-228). Not for e2fsck: it would see the driver's later mount time as a
# time in the future and repair it (e2fsck/super.c:1340-1342). What the driver stamps is not pinned.
FORMAT_TIME = 1767225600   # 2026-01-01T00:00:00Z
START_SIZE = 1 << 20       # the smallest image prepare tries
MAX_SIZE = 4 << 30         # the largest size prepare's doubling and the ENOSPC restart reach; a design may give any larger
                           # explicit size (sparse throughout, at most about 1 GiB of real data: corpus-build section 1)
REFERENCE_SIZE = 1 << 30   # the size of the reference format whose features a small image must keep


class Fatal(Exception):
    pass


def parse_size(s):
    """'8M' -> 8388608 (K, M, G, T; a bare number is bytes)."""
    m = re.match(r"^([0-9]+)([KMGT]?)$", str(s).strip().upper())
    if not m:
        raise Fatal(f"not a size: {s!r}")
    return int(m.group(1)) << {"": 0, "K": 10, "M": 20, "G": 30, "T": 40}[m.group(2)]


def size_text(n):
    for unit, shift in (("T", 40), ("G", 30), ("M", 20), ("K", 10)):
        if n >= 1 << shift and n % (1 << shift) == 0:
            return f"{n >> shift}{unit}"
    return str(n)


NO_SPACE = r"No space left on device|ENOSPC|Errno 28"   # vmjob.py has the same pattern (it runs in the VM without envlib)


def out_of_space(text):
    """True when a step's output says the volume ran out of room (blocks or inodes)."""
    return bool(re.search(NO_SPACE, text or ""))


def space_mark(text):
    """' [ENOSPC]' when the whole of `text` says the volume ran out of room, else ''. An error message keeps only a tail of a
    command's output, and the line that says ENOSPC can be anywhere in it (early in a traceback, many lines before the end):
    the mark on the message lets out_of_space see it whatever the tail cut."""
    return " [ENOSPC]" if out_of_space(text) else ""


# The writers a design names, {"e2fsprogs": "1.43.3", "linux": "3.6"} (its top-level "writers"): an older release that builds the
# image, from env.tsv's `e2fsprogs@<version>` and `linux@<version>` rows (corpus-ext4-setup setup-older-e2fsprogs.sh and
# setup-older-kernel.sh). prepare and build call use_writers; observe never does, so the dump tools, the checker and the view stay
# the pinned ones whatever wrote the image.
WRITERS = {}


def use_writers(fx):
    """Select the writers the fixture entry names (none: the pinned ones); each must have its env.tsv row."""
    WRITERS.clear()
    WRITERS.update({k: str(v) for k, v in (fx.get("writers") or {}).items()})
    for name in WRITERS:
        if name not in ("e2fsprogs", "linux"):
            raise Fatal(f"unknown writer {name!r} (e2fsprogs, linux)")
        row(name)


def row(name):
    """The env.tsv row of the selected `name` (e2fsprogs or linux): the writer the design names, else the pinned one."""
    e = env()
    key = f"{name}@{WRITERS[name]}" if name in WRITERS else name
    if key not in e:
        raise Fatal(f"{ENV_TSV} has no {key} row (corpus-ext4-setup builds older writers)")
    return e[key]


def writer_pin(name):
    """The `pin` of the selected writer's build-record dependency: 'v1.47.4'; 'v7.3 (kernel.org tarball sha256 ...)';
    'v3.6 (kernel.org git <commit>, debian-jessie gcc 4.9.2)'; 'v1.43.3 (git <commit>)'."""
    r = row(name)
    if name == "linux":
        if r[1].startswith("git:"):
            return f"v{r[0]} (kernel.org git {r[1][4:16]}, {r[3] if len(r) > 3 else 'host gcc'})"
        return f"v{r[0]} (kernel.org tarball sha256 {r[1][:16]}...)"
    return f"v{r[0]}" + (f" (git {r[2][:12]})" if len(r) > 2 else "")


def env():
    """{name: [version, ...rest]} from env.tsv (e2fsprogs: version, prefix; linux: version, tarball sha256, kernel folder;
    e2fsprogs@<v>: version, prefix, commit; linux@<v>: version, git:<commit>, kernel folder, toolchain)."""
    out = {}
    try:
        for line in ENV_TSV.read_text().splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                out[parts[0]] = parts[1:]
    except OSError as e:
        raise Fatal(f"cannot read {ENV_TSV}: {e}")
    for need in ("e2fsprogs", "linux"):
        if need not in out:
            raise Fatal(f"{ENV_TSV} has no {need} row")
    return out


def kernel():
    return row("linux")[0]


def e2fs(tool):
    base = Path(row("e2fsprogs")[1])
    for sub in ("sbin", "bin"):
        p = base / sub / tool
        if p.exists():
            return str(p)
    raise Fatal(f"{tool} not found under {base}")


def writer_env():
    """The variables an older e2fsprogs writer's commands add to the tool environment: its own mke2fs.conf. Passed in the logged
    argv (`env MKE2FS_CONFIG=$TOOLS/...`), so the log replays with them."""
    if "e2fsprogs" not in WRITERS:
        return {}
    return {"MKE2FS_CONFIG": str(Path(row("e2fsprogs")[1]) / "etc" / "mke2fs.conf")}


def tool_env():
    """The environment every e2fsprogs tool and proof runs with: the pinned tools first on PATH, UTC times, the pinned mke2fs.conf.
    Always the pinned ones, also with an older writer selected: the logger writes a program PATH finds by its bare name, so an
    older writer runs by its full path (e2fs) and its log names it ($TOOLS/e2fsprogs-<version>/sbin/...)."""
    e = dict(os.environ)
    base = Path(env()["e2fsprogs"][1])
    e["PATH"] = f"{base / 'sbin'}:{base / 'bin'}:" + e.get("PATH", "")
    e["TZ"] = "UTC"
    e["MKE2FS_CONFIG"] = str(base / "etc" / "mke2fs.conf")
    return e


def tool_version(tool):
    """The version line a tool prints (`mkfs.ext4 -V` -> 'mke2fs 1.47.4 (6-Mar-2025)')."""
    r = subprocess.run([e2fs(tool), "-V"], capture_output=True, text=True)
    first = (r.stderr or r.stdout).strip().splitlines()
    return first[0] if first else "unknown"


def kernel_problems(lines):
    """The kernel log's ext4 warning and error lines and stack traces, not its informational lines."""
    return [line for line in lines
            if re.search(r"EXT4-fs (warning|error)|EXT4-fs \(\S+\): (error|warning)|WARNING:|BUG:|Call Trace", line)]


def load_cases(catalog):
    recs = {}
    for line in (Path(catalog) / "cases.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            recs[r["id"]] = r
    return recs


def _logger(record, sub, *args):
    return [sys.executable, str(LOGGER), "--record", str(record), "--on", "linux-host", sub, *map(str, args)]


def log_env(e=None):
    """`e` (default the tool environment) with the placeholder values the logger writes as $REPO, $WORK and $TOOLS
    (fixture.md "Placeholders")."""
    e = dict(tool_env() if e is None else e)
    e.update({"FIXTURE_LOG_REPO": str(REPO), "FIXTURE_LOG_TOOLS": str(TOOLS)})
    if WORK:
        e["FIXTURE_LOG_WORK"] = str(WORK)
    return e


LOG_OUTPUT_CAP = 1 << 20   # the bytes of a logged command's output kept (its last ones): a looping tool (e2fsck 1.41.0 on a
                           # damaged directory) prints without end, and the whole output held in memory grew a build to 30 GB
LOG_TIMEOUT = 3600         # seconds a logged command may run before it and its children are killed


def _descendants(pid):
    """The process ids under `pid` (children first), from /proc."""
    parent = {}
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                parent[int(d.name)] = int((d / "stat").read_text().rsplit(")", 1)[1].split()[1])
            except (OSError, ValueError, IndexError):
                pass
    out, todo = [], [pid]
    while todo:
        kids = [p for p, pp in parent.items() if pp == todo[0]]
        out += kids
        todo = todo[1:] + kids
    return out


def run_capped(argv, env, output, timeout=LOG_TIMEOUT, cap=LOG_OUTPUT_CAP):
    """Run `argv`; returns (exit code, its output's last `cap` bytes as text or None, True when it timed out). Its stdout and
    stderr are read as they come, keeping only the tail (a note of how much was dropped first). After `timeout` seconds every
    process under it is killed (so the logger, `argv` itself, still logs the step's exit), then `argv` if it does not end."""
    import signal
    import threading
    p = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE if output else subprocess.DEVNULL,
                         stderr=subprocess.STDOUT if output else None)
    kept, dropped = bytearray(), [0]

    def reader():
        for chunk in iter(lambda: p.stdout.read1(1 << 16), b""):
            kept.extend(chunk)
            if len(kept) > cap:
                dropped[0] += len(kept) - cap
                del kept[:len(kept) - cap]
    t = threading.Thread(target=reader, daemon=True) if output else None
    if t:
        t.start()
    timed_out = False
    try:
        p.wait(timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        for pid in reversed(_descendants(p.pid)):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    if t:
        t.join(30)
    text = None
    if output:
        text = (f"[{dropped[0]} bytes of output dropped]\n" if dropped[0] else "") + kept.decode("utf-8", "surrogateescape")
    return p.returncode, text, timed_out


def log(record, *args, case=(), check=True, extra_env=None, output=False, timeout=LOG_TIMEOUT):
    """Run a command through the logger (fixture-log.py run); returns its exit code, or (exit code, output lines) with `output`
    (the last LOG_OUTPUT_CAP bytes). `extra_env` adds variables to the tool environment. A command still running after `timeout`
    seconds is killed and fails the build, whatever `check` says. Output bytes that are not UTF-8 (a name of raw bytes) come back
    as surrogate escapes, as Python's own file names do."""
    argv = _logger(record, "run") + [x for c in case for x in ("--case", c)]
    e = log_env()
    e.update(extra_env or {})
    rc, out, timed_out = run_capped(argv + ["--"] + [str(a) for a in args], e, output, timeout)
    if timed_out:
        raise Fatal(f"killed after {timeout} s: {' '.join(str(a) for a in args)}"
                    + (f": {out.strip()[-300:]}" if output else ""))
    if check and rc != 0:
        tail = f": {out.strip()[-300:]}{space_mark(out)}" if output else ""
        raise Fatal(f"exit {rc}: {' '.join(str(a) for a in args)}{tail}")
    return (rc, [x for x in out.splitlines() if x.strip()]) if output else rc


def log_note(record, text, case=()):
    subprocess.run(_logger(record, "note") + [x for c in case for x in ("--case", c)] + [text], check=True,
                   stdout=subprocess.DEVNULL, env=log_env())


def sibling_disks(disk):
    """The other files of a multi-file fixture beside `disk` (<slug>-img0.dd): <slug>-img1.dd, <slug>-img2.dd, ... that exist, in
    order (an external journal device is -img1). [] for a single-file fixture."""
    disk = Path(disk)
    m = re.fullmatch(r"(.+)-img0(\.[a-z0-9]+)", disk.name)
    out = []
    if m:
        n = 1
        while (disk.parent / f"{m.group(1)}-img{n}{m.group(2)}").is_file():
            out.append(disk.parent / f"{m.group(1)}-img{n}{m.group(2)}")
            n += 1
    return out


def vm_job(disk, job_args, record=None, case=(), work=None, label="vm", crash=False, kernel_version=None, gdb=None):
    """Run vmjob.py inside the build VM with `disk` as /dev/vda and its sibling files (sibling_disks: an external journal device)
    as /dev/vdb, ...; returns its result object (vmjob.py). With `record`, the vm-run.sh
    call is logged (`run`, with `case`) and the VM's own partial record is saved under `work` and merged into it.
    vmjob.py prints its result with ensure_ascii=False, so a name of raw bytes (EXT4-NAME-005) arrives as those bytes: the output
    is decoded with surrogate escapes, and the record part is written back as ASCII JSON (\\udcXX).
    With `crash` the boot is expected to end without an unmount (a design's crash step, vmjob.py): vm-run.sh --crash then exits 0
    when the VM was ended by the step (its /job/crash marker), and the logged vm-run.sh entry shows --crash.
    `kernel_version` boots that kernel instead of the selected one (replay.py: the kernel the build's vm-run.sh call logged).
    `gdb` (a crash step {"crash": "gdb"}): a gdb script, by its repository path; the call runs vm-run.sh --gdb through
    tools/corpus/common/gdbcut.py with that kernel's vmlinux, logged as one command (replay.py finds the script there)."""
    # --smp 1 explicit, so the build record shows it: block placement of small files depends on the CPU (vm-run.sh --smp).
    # CORPUS_VM_MEM (optional): the VM's memory (vm-run.sh --mem, default 2G), for a view of millions of entries
    mem = ["--mem", os.environ["CORPUS_VM_MEM"]] if os.environ.get("CORPUS_VM_MEM") else []
    argv = [VM_RUN, "--kernel", kernel_version or kernel(), "--smp", "1", *mem, "--disk", str(disk)] \
        + [x for d in sibling_disks(disk) for x in ("--disk", str(d))] + (["--crash"] if crash else []) \
        + ["--", "python3", str(VMJOB), *map(str, job_args)]
    if gdb:
        kv = kernel_version or kernel()
        argv = ["python3", str(COMMON / "gdbcut.py"), str(gdb), str(TOOLS / "kernels" / f"linux-{kv}" / "vmlinux"), "--",
                argv[0], "--gdb", *argv[1:]]
    if record:
        argv = _logger(record, "run") + [x for c in case for x in ("--case", c)] + ["--"] + argv
    r = subprocess.run(argv, env=log_env(), capture_output=True, text=True, errors="surrogateescape")
    res = None
    for line in r.stdout.splitlines():
        if line.startswith(MARK):
            res = json.loads(line[len(MARK):])
    if res is None:
        raise Fatal(f"the VM gave no result (exit {r.returncode}): {(r.stdout + r.stderr).strip()[-400:]}"
                    f"{space_mark(r.stdout + r.stderr)}")
    if work:
        Path(work).mkdir(parents=True, exist_ok=True)
        Path(work, f"{label}.dmesg.log").write_text("\n".join(res.get("dmesg") or []) + "\n", errors="surrogateescape")
    if record and res.get("record"):
        part = Path(work) / f"{label}.build.json"
        part.write_text(json.dumps(res["record"], indent=2) + "\n")
        subprocess.run(_logger(record, "merge", part), check=True, stdout=subprocess.DEVNULL, env=log_env())
    if res.get("error"):
        err = Fatal(f"in the VM: {res['error']}")
        err.result = res   # the VM's result all the same (uname, dmesg): observe records a refused mount from it
        raise err
    if r.returncode != 0:
        raise Fatal(f"vm-run.sh exit {r.returncode}")
    return res

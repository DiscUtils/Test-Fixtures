"""Shared helpers of the Phase 2 engine's prepare, build and observe, and of replay.py: the format in use (formats.py), its pinned
environment (/opt/corpus/env-<fs>.tsv, or the file the format's ENV_FILE names; made by its setup skill), the build VM call
(vm-run.sh with vmjob.py inside), the logger, and the fixture's paths. use(fs) selects the format first.
Runs in WSL as root. Python 3.9+, standard library only. Not run by itself.
"""
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import formats  # noqa: E402
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "common"))
import casebook  # noqa: E402
import fixturelib as fl  # noqa: E402

HERE = Path(__file__).resolve().parent          # tools/corpus/phase2
REPO = formats.REPO
COMMON = REPO / "tools" / "corpus" / "common"
LOGGER = COMMON / "fixture-log.py"
CONTENT = COMMON / "content.py"
VMJOB = HERE / "vmjob.py"
# set by use(fs)
FS = FMT = None                                 # the catalog's name and its formats.Format
CATALOG = TRIGGERS = PROOFS = None              # catalog/<fs> and the per-case scripts older fixtures were built with
ENV_TSV = TOOLS = VM_RUN = None                 # TOOLS: the pinned tools' install root, $TOOLS in a log


def use(fs):
    """Select the format every other function works for."""
    global FS, FMT, CATALOG, TRIGGERS, PROOFS, ENV_TSV, TOOLS, VM_RUN
    FMT = formats.load(fs)
    FS = fs
    CATALOG = REPO / "catalog" / fs
    TRIGGERS, PROOFS = CATALOG / "triggers", CATALOG / "proofs"
    ENV_TSV = Path(os.environ.get("CORPUS_ENV") or f"/opt/corpus/{FMT.ENV_FILE}")
    TOOLS = Path(os.environ.get("CORPUS_TOOLS") or ENV_TSV.parent)
    # this checkout's, which has the options this engine asks for; an installed copy may be older, and is never overwritten
    VM_RUN = os.environ.get("CORPUS_VM_RUN", str(REPO / ".claude/skills/corpus-base-setup/scripts/vm/vm-run.sh"))
    WRITERS.clear()
    return FMT


MARK = "@@CORPUS-RESULT@@ "
WORK = None   # the fixture's scratch folder of the running build ($WORK in its log); prepare sets it

MAX_SIZE = 4 << 30         # the largest size prepare's doubling and the ENOSPC restart reach; a design may give any larger
                           # explicit size (sparse throughout, at most about 1 GiB of real data: corpus-build section 1)
REFERENCE_SIZE = 1 << 30   # the size of the reference format whose features a small image must keep


Fatal = formats.Fatal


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
# image, from the environment file's `<package>@<version>` and `linux@<version>` rows. prepare and build call use_writers; observe
# never does, so the dump tools, the checker and the view stay the pinned ones whatever wrote the image.
WRITERS = {}


def use_writers(fx):
    """Select the writers the fixture entry names (none: the pinned ones); each must have its row. Also the sector size of its disks."""
    size = (fx.get("configuration") or {}).get("sector_size", 512)
    if size not in fl.SECTOR_SIZES:
        raise Fatal(f"configuration.sector_size is 512 or 4096: {size!r}")
    fl.SECTOR, fl.KERNEL_WORDS = size, (fx.get("configuration") or {}).get("kernel_words", "")
    WRITERS.clear()
    WRITERS.update({k: str(v) for k, v in (fx.get("writers") or {}).items()})
    for name in WRITERS:
        if name not in (*FMT.PACKAGES, "linux"):
            raise Fatal(f"unknown writer {name!r} ({', '.join((*FMT.PACKAGES, 'linux'))})")
        row(name)


def row(name):
    """The environment file's row of the selected `name` (a package or linux): the writer the design names, else the pinned one."""
    e = env()
    key = f"{name}@{WRITERS[name]}" if name in WRITERS else name
    if key not in e:
        raise Fatal(f"{ENV_TSV} has no {key} row (corpus-{FS}-setup builds the tools and kernels)")
    return e[key]


def tag(name, version):
    """A version as its release tag: v7.3, or as the format's TAGS writes the package's."""
    return FMT.TAGS.get(name, "v{}").format(version)


def writer_pin(name):
    """The `pin` of the selected writer's build-record dependency: 'v1.47.4'; 'v7.3 (kernel.org tarball sha256 ...)';
    'v3.6 (kernel.org git <commit>, debian-jessie gcc 4.9.2)'; 'v1.43.3 (git <commit>)'."""
    r = row(name)
    if name == "linux":
        return other_kernel_pin(r) if name in WRITERS else linux_pin(r)
    return tag(name, r[0]) + (f" (git {r[2][:12]})" if len(r) > 2 else "")


def other_kernel_pin(r):
    """The pin of a `linux@<version>` row: a writer's or a step group's kernel."""
    if r[1].startswith("git:"):
        return f"v{r[0]} (kernel.org git {r[1][4:16]}, {r[3] if len(r) > 3 else 'host gcc'})"
    return f"v{r[0]} (kernel.org tarball sha256 {r[1][:16]}...)"


def linux_pin(r):
    """The pin of the pinned kernel's row: its release tag, the tarball, and the configuration's name where the row has one
    ('7.3-all': 'v7.3 (kernel.org tarball sha256 ..., configuration 7.3-all)')."""
    version = re.match(r"[0-9.]+(-rc[0-9]+)?", r[0])
    version = version.group(0) if version else r[0]
    return f"v{version} (kernel.org tarball sha256 {r[1][:16]}...{'' if version == r[0] else ', configuration ' + r[0]})"


def env():
    """{name: [version, ...rest]} from the environment file (a package: version, prefix; linux: version, tarball sha256, kernel
    folder; <package>@<v>: version, prefix, commit; linux@<v>: version, git:<commit>, kernel folder, toolchain)."""
    out = {}
    try:
        for line in ENV_TSV.read_text().splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                out[parts[0]] = parts[1:]
    except OSError as e:
        raise Fatal(f"cannot read {ENV_TSV}: {e}")
    for need in (*FMT.PACKAGES, "linux"):
        if need not in out:
            raise Fatal(f"{ENV_TSV} has no {need} row")
    return out


@contextlib.contextmanager
def made_once(folder):
    """The folder of something built once by whoever comes first: yields a new empty folder to build it in, which gets the name `folder` at
    the end, or None when it is there. Others wait. The lock goes with the process."""
    import fcntl
    folder.parent.mkdir(parents=True, exist_ok=True)
    with open(folder.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if folder.is_dir():
            yield None
            return
        tmp = folder.with_suffix(".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        yield tmp
        tmp.rename(folder)


def bases_root():
    return Path(os.environ.get("CORPUS_BASES") or Path(os.environ.get("CORPUS_WORK_ROOT", "/root")) / "corpus-bases")


def copy_sparse(src, dest):
    subprocess.run(["cp", "-a", "--sparse=always", str(src), str(dest)], check=True)


def kernel_label(r):
    """What vm-run.sh --kernel calls the kernel of a linux row: its folder's name without `linux-` (a folder may hold another
    configuration of the same version: linux-7.3-all), else the version."""
    folder = Path(r[2]).name if len(r) > 2 else ""
    return folder[len("linux-"):] if folder.startswith("linux-") else r[0]


def kernel():
    return kernel_label(row("linux"))


def tool_row(name):
    """The TOOL_ROWS row that `tool(name)` finds the program in, or None when it is one of a package's (or `sh`)."""
    if name == "sh":
        return None
    at = tool(name)
    under = lambda p: at in [str(Path(row(p)[1]) / sub / name) for sub in ("sbin", "bin", ".")]  # noqa: E731
    return None if any(under(p) for p in FMT.PACKAGES) else next(p for p in FMT.TOOL_ROWS if under(p))


def tool_row_pin(name):
    """The `pin` of a TOOL_ROWS row's dependency: as writer_pin where the row has a commit, else its version and where the package is
    from ('9:1.1.11-3.5 (ubuntu-noble)')."""
    r = row(name)
    if len(r) > 2 and re.fullmatch(r"[0-9a-f]{40}", r[2]):
        return writer_pin(name)
    return r[0] + (f" ({r[2]})" if len(r) > 2 else "")


def tool(name):
    """The full path of a program of the selected packages, else of the format's TOOL_ROWS; el.Fatal when none has it: a program of
    the distribution has no pinned version. `sh` is itself (a format command that needs a pipe)."""
    if name == "sh":
        return name
    bases = [Path(row(p)[1]) for p in (*FMT.PACKAGES, *FMT.TOOL_ROWS)]
    for base in bases:
        for sub in ("sbin", "bin", "."):   # a TOOL_ROWS row may name the folder itself (/usr/sbin)
            p = base / sub / name
            if p.is_file():
                return str(p)
    raise Fatal(f"{name} not found under {', '.join(map(str, bases)) or 'any package (the format names no PACKAGES)'}")


def writer_env():
    """The variables an older writer's commands add to the tool environment (the format's writer_env: its own configuration
    file). Passed in the logged argv (`env NAME=$TOOLS/...`), so the log replays with them."""
    old = {p: Path(row(p)[1]) for p in FMT.PACKAGES if p in WRITERS}
    return FMT.writer_env(old) if old else {}


def tool_env():
    """The environment every tool and proof runs with: the pinned packages first on PATH, UTC times, the format's own variables.
    Always the pinned ones, also with an older writer selected: the logger writes a program PATH finds by its bare name, so an
    older writer runs by its full path (tool) and its log names it ($TOOLS/<package>-<version>/sbin/...)."""
    e = dict(os.environ)
    rows = env()
    bases = {p: Path(rows[p][1]) for p in FMT.PACKAGES}
    e["PATH"] = "".join(f"{b / 'sbin'}:{b / 'bin'}:" for b in bases.values()) + e.get("PATH", "")
    e["TZ"] = "UTC"
    e.update(FMT.tool_env(bases))
    return e


def resolved(argv):
    """`argv` with a program given by its bare name as its full path (tool)."""
    argv = [str(a) for a in argv]
    n = formats.program(argv)
    return argv if "/" in argv[n] or os.sep in argv[n] else [*argv[:n], tool(argv[n]), *argv[n + 1:]]


TOOL_LIMIT = formats.TOOL_LIMIT   # observe.py sets a design's


def run_tool(argv, cwd=None, shown=None):
    """Run a dump, checker or reader command with the tool environment (formats.run_to_end, with TOOL_LIMIT seconds, which also says how long it
    took and how much memory)."""
    return formats.run_to_end(resolved(argv), TOOL_LIMIT, shown or argv, cwd=cwd, env=tool_env())


# lines of a problem in any format's boot: stack traces, and the block layer's (a read past the disk's end, a failed one)
PROBLEMS = r"WARNING:|BUG:|Call Trace|I/O error, dev |attempt to access beyond end of device"


# lines of a kernel that crashed: it stopped (a panic), or it killed what ran at that moment (an oops)
CRASHES = r"Kernel panic|\bOops\b|BUG: unable to handle|kernel BUG at|general protection fault|double fault|divide error|stack guard page was hit|" \
          r"stack-protector: Kernel stack is corrupted|[Tt]riple fault"


def kernel_crash(*texts):
    """The first line that says that the kernel crashed, or None."""
    return next((line.strip()[:300] for t in texts for line in t.splitlines() if re.search(CRASHES, line)), None)


def console(said):
    """The text of the console log that vm-run.sh names in what it `said`, '' without one."""
    m = re.search(r"\(console: (\S+)\)", said)
    return Path(m[1]).read_text(errors="replace") if m and Path(m[1]).is_file() else ""


def vm_route():
    """How the build VM runs here: with KVM, or emulated (a user without access to /dev/kvm, whose QEMU is started without it)"""
    return "qemu-kvm" if os.access("/dev/kvm", os.R_OK | os.W_OK) else "qemu, emulated without KVM"


def vm_word():
    """What a build note says of a VM without KVM"""
    route = vm_route()
    return "" if route == "qemu-kvm" else f" ({route})"


def kernel_problems(lines):
    """The kernel log's warning and error lines of the driver (the format's KERNEL_PROBLEMS) and the engine's PROBLEMS, not
    informational lines, from the job's start on (formats.KMSG_MARK; without the mark, which an overflowing log loses, all lines)."""
    pattern = "|".join(x for x in (FMT.KERNEL_PROBLEMS, PROBLEMS) if x)
    start = next((i for i, line in enumerate(lines) if formats.KMSG_MARK in line), -1)
    lines = lines[start + 1:]
    return [line for line in lines if re.search(pattern, line)]


def read_write_lines(lines):
    """A reader run's kernel log in two: (the lines of a read-write open that was refused, the rest). The first is empty when the
    volume was opened read-only at no second try (vmjob.open_reader)."""
    n = next((i for i, line in enumerate(lines) if formats.READ_ONLY_MARK in line), None)
    return ([], lines) if n is None else (lines[:n], lines[n + 1:])


def context_lines(lines):
    """A reader run's kernel log in two: (the lines of the cases' reads, those of their context, read last; vmjob.read_context)."""
    n = next((i for i, line in enumerate(lines) if formats.CONTEXT_MARK in line), len(lines))
    return lines[:n], lines[n + 1:]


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
    return (rc, [x for x in formats.lines(out) if x.strip()]) if output else rc


def log_note(record, text, case=()):
    """The text goes through stdin: the commands of many host steps are longer than one argument may be (128 KiB)."""
    subprocess.run(_logger(record, "note") + [x for c in case for x in ("--case", c)] + ["--stdin"], check=True,
                   input=text.encode("utf-8", "surrogateescape"), stdout=subprocess.DEVNULL, env=log_env())


def sibling_disks(disk):
    """The other files of a multi-file fixture beside `disk` (<slug>-img0.dd): <slug>-img1.dd, <slug>-img2.dd, ... that exist, in
    order (ext4: an external journal device is -img1). [] for a single-file fixture."""
    disk = Path(disk)
    m = re.fullmatch(r"(.+)-img0(\.[a-z0-9]+)", disk.name)
    out = []
    if m:
        n, there = 1, set(fl.kept_files(disk.parent, f"{m.group(1)}-img*{m.group(2)}"))   # a store file may be kept as .zst
        while (disk.parent / f"{m.group(1)}-img{n}{m.group(2)}") in there:
            out.append(disk.parent / f"{m.group(1)}-img{n}{m.group(2)}")
            n += 1
    return out


def merge_record(record, part):
    subprocess.run(_logger(record, "merge", part), check=True, stdout=subprocess.DEVNULL, env=log_env())


class Stuck(Fatal):
    """The kernel did not come back from the open of a volume, or from an access: `word` (record-format section 7: `hangs`, `crashes`), `at` (open, access,
    close), the `object` and the operation `op` as a view's `errors` name them, the kernel's `line` or None, the `frames` of the call that hung, the
    `seconds` each run waited, `lines` (what the console showed, for the kernel log), `uname`. The disks are as before the job."""

    def __init__(self, word, step, line=None, held=None, seconds=(), lines=(), uname=None):
        self.word, self.at, self.object, self.op = word, step.get("at"), step.get("object"), step.get("op")
        self.line, self.held, self.seconds, self.lines, self.uname = line, held or {}, list(seconds), list(lines), uname
        super().__init__(f"the kernel {'crashed' if word == 'crashes' else 'did not come back'} at the {self.at}"
                         + (f" of {self.object}" if self.object else "") + (f" ({self.op})" if self.op else "") + (f": {line}" if line else ""))

    @property
    def place(self):
        return self.at, self.object, self.op

    def record(self):
        """What the observation keeps."""
        return {"word": self.word, **({"kind": "no-return"} if self.word == "hangs" else {}), "at": self.at, **{k: v for k, v in (("object", self.object), ("op", self.op), ("line", self.line)) if v},
                **({"held": self.held} if self.held.get("frames") or self.held.get("state") else {}),
                **({"seconds": self.seconds} if self.seconds else {})}


UNBROKEN = None   # (the text of the design's "refusal", the volume before the break), set by observe.py: for the jobs that a plug-in starts itself
OPENED = ("view", "read")   # the jobs that open the volume as a reader does, and say where they are (vmjob.py --watch)
AFTER = 30                  # seconds a VM may still run after its kernel crashed, or after its job's result


def crash_line(text):
    """The kernel's line of a crash with the function it was in, without its time; None without a crash."""
    line = kernel_crash(text)
    if not line:
        return None
    at = re.search(r"RIP: 0010:(\S+)", text[text.index(line[:200]):])
    return re.sub(r"^.*?\[ *\d+\.\d+\] *", "", line) + (f" at {at[1]}" if at else "")


def run_watched(argv, disks, limit, known=(), total=None):
    """vm-run.sh of a view or a reader run, alone in its boot: the finished process, or Stuck. It hangs when neither a step of the job nor a byte that it or
    its commands read came for a time (`limit`, half of batch.LIMIT, at first), twice, at the same place: the second run has a quiet console and four
    times as long, so a slow console or a loaded host is no hang. One run is enough where the volume is `known` to hang (places of earlier jobs on the same
    bytes). `disks` are put back before a second run and when it is Stuck. Fatal when the two runs stop at different places."""
    first, kept = None, [(Path(d), Path(f"{d}.before")) for d in disks]
    for d, copy in kept:
        subprocess.run(["cp", "--sparse=always", str(d), str(copy)], check=True)
    try:
        for quiet, stall in ((False, limit), (True, limit * 4)):
            job = Path(tempfile.mkdtemp(prefix="vm-job."))
            again = [argv[0], *(["--quiet"] if quiet else []), "--job-dir", str(job), *argv[1:], "--watch", *(["--case-limit", str(int(stall))] if quiet and "read" in argv else [])]
            r = run_until(again, total and total * (4 if quiet else 1), job / "console.log", stall)
            if isinstance(r, subprocess.CompletedProcess):
                if r.returncode == 0:   # else its console log is what says why
                    shutil.rmtree(job, ignore_errors=True)
                stuck = next((json.loads(line[len(MARK):]).get("stuck") for line in formats.lines(r.stdout) if line.startswith(MARK)), None)
                if not stuck:
                    return r
                r = Stuck("hangs", stuck, seconds=[stall])   # the kernel let a signal end the access
            shutil.rmtree(job, ignore_errors=True)
            if first:
                r.seconds, r.lines = first.seconds + r.seconds, first.lines + r.lines
                r.held = r.held or first.held
            for d, copy in kept:
                subprocess.run(["cp", "--sparse=always", str(copy), str(d)], check=True)
            if r.word == "crashes" or r.place in known:
                raise r
            if first and first.place != r.place:
                raise Fatal(f"no end in {stall:.0f} s without a sign of life, but not where the run before stood ({first.at} {first.object} {first.op}, then "
                            f"{r.at} {r.object} {r.op}): no hang of the volume's, the host or the console is slow")
            if first:
                raise r
            first = r
            print(f"{r}: no sign of life in {stall:.0f} s, once more with a quiet console and {limit * 4:.0f} s", file=sys.stderr, flush=True)
    finally:
        for _, copy in kept:
            copy.unlink(missing_ok=True)


def job_folder(pid):
    """The host's folder of the job of the vm-run.sh under process `pid`, as its QEMU has it; None before that runs."""
    for p in _descendants(pid):
        try:
            m = re.search(r"\bid=job,path=([^,\0]+)", Path(f"/proc/{p}/cmdline").read_text(errors="replace"))
        except OSError:
            continue
        if m:
            return Path(m[1])
    return None


def run_limited(argv, limit):
    """vm-run.sh (logged or not), its output kept. After `limit` seconds (None: no limit) it and its QEMU are killed, and Fatal. The same AFTER seconds after
    the kernel crashed, when the VM still runs then: a process that an oops ended may never return."""
    p = subprocess.Popen(argv, env=log_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="surrogateescape", start_new_session=True)
    start, job, died, line = time.monotonic(), None, None, None
    while True:
        try:
            out, err = p.communicate(timeout=min(1, limit or 1))
            return subprocess.CompletedProcess(argv, p.returncode, out, err)
        except subprocess.TimeoutExpired:
            now = time.monotonic()
        job = job or job_folder(p.pid)
        if job and not died and (job / "console.log").is_file():
            line = kernel_crash((job / "console.log").read_text(errors="replace"))
            died = now if line else None
        if died and now - died > AFTER or limit and now - start > limit:
            os.killpg(p.pid, signal.SIGKILL)   # the session started above
            p.communicate()
            if line:
                raise crashed(line)
            raise Fatal(f"the VM gave no result in {limit} s, alone in its boot: the image hangs the kernel or a tool, or needs a longer "
                        "$CORPUS_VM_LIMIT")


def said_in(path):
    """The JSON object in a file that the VM writes again and again, {} when there is none or only a part of it."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def run_until(argv, limit, log, stall):
    """vm-run.sh of a watched job, `log` its console's: the finished process, or Stuck when it gives no sign of life for `stall` seconds, or when the kernel
    crashed and AFTER seconds later there is no result. A VM that does not end after its job's result is killed: the result counts. Fatal when a job that
    goes on takes more than `limit` seconds (None: any time)."""
    p = subprocess.Popen(argv, env=log_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="surrogateescape", start_new_session=True)
    start = alive = time.monotonic()
    last, died, done, result = None, None, None, None
    while True:
        try:
            out, err = p.communicate(timeout=1)
            return subprocess.CompletedProcess(argv, p.returncode, out, err)
        except subprocess.TimeoutExpired:
            now = time.monotonic()
        where, pulse, shown = said_in(log.with_name("where.json")), said_in(log.with_name("pulse.json")), log.read_text(errors="replace") if log.is_file() else ""
        sign = {k: where.get(k) for k in ("at", "object", "op")}, pulse.get("count")
        alive, last = (now, sign) if sign != last else (alive, last)
        died = died or (now if kernel_crash(shown) else None)
        done = done or (now if where.get("at") == "result" else None)
        if done and now - done > AFTER:
            said = log.with_name("out.log").read_text(errors="surrogateescape")
            result = said if MARK in said and said.endswith("\n") else None
        still = not done and now - alive > stall
        if not (result or died and not done and now - died > AFTER or still or limit and now - start > limit):
            continue
        os.killpg(p.pid, signal.SIGKILL)   # the session started above: vm-run.sh and its QEMU
        p.communicate()
        if result:
            return subprocess.CompletedProcess(argv, 0, result, "")
        if not died and still and where.get("at") in (None, "start"):
            raise Fatal(f"the VM gave no sign of life in {stall:.0f} s, before the volume was opened: the host, not the volume")
        if died or still:
            return Stuck("crashes" if died else "hangs", where, crash_line(shown), pulse.get("held"), [] if died else [stall], shown.splitlines(), where.get("uname"))
        raise Fatal(f"no end of the job in {limit:.0f} s, alone in its boot, though it goes on: a loop, or it needs a longer $CORPUS_VM_LIMIT")


def crashed(line, what="the job"):
    """Fatal for a job that the kernel's crash ended: `crashed` holds the kernel's line."""
    err = Fatal(f"the kernel crashed in {what}: {line}")
    err.crashed = line
    return err


def odd_sized(disks):
    """The disks whose size is no multiple of 4096, which QEMU does not open with cache=none (vm-run.sh)."""
    return [Path(d) for d in disks if Path(d).stat().st_size % 4096]


def vm_job(disk, job_args, record=None, case=(), work=None, label="vm", crash=False, kernel_version=None, gdb=None, known=()):
    """Run vmjob.py inside the build VM with `disk` as /dev/vda and its sibling files (sibling_disks)
    as /dev/vdb, ...; returns its result object (vmjob.py). With `record`, the vm-run.sh
    call is logged (`run`, with `case`) and the VM's own partial record is saved under `work` and merged into it.
    vmjob.py prints its result with ensure_ascii=False, so a name of raw bytes (EXT4-NAME-005) arrives as those bytes: the output
    is decoded with surrogate escapes, and the record part is written back as ASCII JSON (\\udcXX).
    With `crash` the boot is expected to end without an unmount (a design's crash step, vmjob.py): vm-run.sh --crash then exits 0
    when the VM was ended by the step (its /job/crash marker), and the logged vm-run.sh entry shows --crash.
    A view or a reader run (OPENED) from which the kernel does not come back, or in which it crashes, is Stuck; `known`: run_watched.
    `kernel_version` boots that kernel instead of the selected one (replay.py: the kernel the build's vm-run.sh call logged).
    `gdb` (a crash step {"crash": "gdb"}): a gdb script, by its repository path; the call runs vm-run.sh --gdb through
    tools/corpus/common/gdbcut.py with that kernel's vmlinux, logged as one command (replay.py finds the script there)."""
    if (kernel_version or kernel()).startswith("2.6."):
        raise Fatal(f"kernel {kernel_version or kernel()} cannot run {VMJOB.name} {job_args[0]}: a 2.6 kernel takes a design's steps only (oldkernel.py)")
    aside = None   # a plug-in's own mount (the checker's of a replayed copy): the design's refusal holds there too
    if UNBROKEN and job_args[0] in OPENED and "--refusal" not in job_args and not sibling_disks(disk):
        aside = Path(disk).with_name(Path(disk).name.replace("-img0.", "-img1."))
        if aside == Path(disk):
            raise Fatal(f"{Path(disk).name}: no -img0 in the name, so the volume before the break has no place beside it")
        subprocess.run(["cp", "--sparse=always", str(UNBROKEN[1]), str(aside)], check=True)
        job_args = [*job_args, "--refusal", UNBROKEN[0]]
    try:
        res = _vm_job(disk, job_args, record, case, work, label, crash, kernel_version, gdb, known)
    finally:
        if aside:
            aside.unlink(missing_ok=True)
    if aside:   # the caller asked about its own volume
        res["dmesg"] = [x for x in res.get("dmesg") or [] if not re.search(r"\bvdb\b", x)]
    return res


def _vm_job(disk, job_args, record, case, work, label, crash, kernel_version, gdb, known):
    """vm_job, on the disks that are there."""
    # --smp 1 explicit, so the build record shows it: block placement of small files depends on the CPU (vm-run.sh --smp).
    # CORPUS_VM_MEM (optional): the VM's memory (vm-run.sh --mem, default 2G), for a view of millions of entries
    mem = ["--mem", os.environ["CORPUS_VM_MEM"]] if os.environ.get("CORPUS_VM_MEM") else []
    sector = ["--sector-size", str(fl.SECTOR)] if fl.SECTOR != 512 else []   # in the logged call, so replay boots such drives
    words = ["--append", fl.KERNEL_WORDS] if fl.KERNEL_WORDS else []
    argv = [VM_RUN, "--kernel", kernel_version or kernel(), "--smp", "1", *mem, *words, *sector, "--disk", str(disk)] \
        + [x for d in sibling_disks(disk) for x in ("--disk", str(d))] + (["--crash"] if crash else []) \
        + ["--", "python3", str(VMJOB), "--fs", FS] \
        + (["--missing", ",".join(map(str, FMT.missing))] if getattr(FMT, "missing", ()) else []) \
        + [x for k, v in (("--env", "CORPUS_ENV"), ("--tools", "CORPUS_TOOLS"), ("--plugins", "CORPUS_PLUGINS")) if os.environ.get(v)
           for x in (k, os.environ[v])] \
        + [x for p, v in WRITERS.items() if p != "linux" for x in ("--writer", f"{p}={v}")] + [str(x) for x in job_args]
    if gdb:
        kv = kernel_version or kernel()
        argv = ["python3", str(COMMON / "gdbcut.py"), str(gdb), str(TOOLS / "kernels" / f"linux-{kv}" / "vmlinux"), "--",
                argv[0], "--gdb", *argv[1:]]
    if record:
        argv = _logger(record, "run") + [x for c in case for x in ("--case", c)] + ["--"] + argv
        for d in odd_sized([disk, *sibling_disks(disk)]):
            log_note(record, f"disk cache: {d.name} has {d.stat().st_size} bytes, no multiple of 4096: the next boot writes it through the host's page cache (QEMU cache=writeback) and syncs it at its end")
    server = os.environ.get("CORPUS_VM_SERVER")   # one VM for many jobs (batch.py); a build's boots are logged, and stay their own
    limit, res = None, None
    if server and not (record or crash or gdb or sector or words):   # a batch VM has its own command line and 512-byte drives
        import batch
        limit = batch.LIMIT
        res = batch.ask(server, kernel_version or kernel(), mem, [disk, *sibling_disks(disk)], argv[argv.index(str(VMJOB)) + 1:], f"{Path(disk).name} {label}")
    if res and (res.get("stuck") or res.get("crash")):
        res = None
    watched = job_args[0] in OPENED and not (record or crash or gdb)
    if res:
        r = subprocess.CompletedProcess(argv, 0, "", "")
    elif watched:
        import batch
        r = run_watched(argv, [disk, *sibling_disks(disk)], batch.LIMIT / 2, known, limit)
    else:
        if limit and job_args[0] == "hook":   # a check, a repair and a check again, each to the end of its own limit
            limit = max(limit, 3 * TOOL_LIMIT + 60)
        r = run_limited(argv, limit)
    for line in formats.lines(r.stdout):
        if line.startswith(MARK):
            res = json.loads(line[len(MARK):])
    if res is None:
        shown = console(r.stdout + r.stderr)
        line = kernel_crash(shown, r.stdout + r.stderr)
        if line and watched:   # a panic ended the VM
            m = re.search(r"\(console: (\S+)\)", r.stdout + r.stderr)
            where = said_in(Path(m[1]).with_name("where.json")) if m else {}
            raise Stuck("crashes", where, crash_line(shown or r.stdout + r.stderr), lines=shown.splitlines(), uname=where.get("uname"))
        if line:
            raise crashed(line, f"the VM's `{job_args[0]}`")
        raise Fatal(f"the VM gave no result (exit {r.returncode}): {(r.stdout + r.stderr).strip()[-400:]}"
                    f"{space_mark(r.stdout + r.stderr)}")
    if work:
        Path(work).mkdir(parents=True, exist_ok=True)
        Path(work, f"{label}.dmesg.log").write_text("\n".join(res.get("dmesg") or []) + "\n", errors="surrogateescape")
    if record and res.get("record"):
        part = Path(work) / f"{label}.build.json"
        part.write_text(json.dumps(res["record"], indent=2) + "\n")
        merge_record(record, part)
    if res.get("crash"):
        raise Stuck("crashes", res["crash"], crash_line("\n".join(res["dmesg"])), lines=res["dmesg"], uname=res["uname"])
    if res.get("error"):
        line = None if res.get("refused") else kernel_crash("\n".join(res.get("dmesg") or []))   # an oops killed the command, and the job went on to say that it failed
        err = crashed(line, f"the VM's `{job_args[0]}` ({res['error']})") if line else Fatal(f"in the VM: {res['error']}")
        err.result = res   # the VM's result all the same (uname, dmesg): observe records a refused mount from it
        err.refused = bool(res.get("refused"))   # the driver refused to open the volume
        raise err
    if r.returncode != 0:
        raise Fatal(f"vm-run.sh exit {r.returncode}")
    return res

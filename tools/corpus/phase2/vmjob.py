#!/usr/bin/env python3
"""The part of prepare, build and observe that runs inside the build VM (vm-run.sh), as root, with the image as /dev/vda, the
fixture's other disks as /dev/vdb, ... and the repository readable at its WSL path. Started by envlib.vm_job; not run by hand.
What is the format's own comes from its plug-in (formats.py), which gets this module as `vm`: "mount" and "umount" below are its
open_commands and close_commands.

Usage (inside the VM; every command also takes --fs FS, --env FILE and --tools DIR (the environment file and the tools' root, default
/opt/corpus), --plugins DIR, --type T (another mount type), and --writer PACKAGE=VERSION (a build's older writer)):
    vmjob.py prepare --opts O                         mount, mkdir /cases, sync, umount (each logged)
    vmjob.py build --opts O --seed S --case ID...     mount, each case's trigger (logged with --case), sync, umount
    vmjob.py view [--opts O] [--as-given] --seed S [--keys F] [--contents F]      mount with the format's view_options (--as-given: with O itself); one line per entry and the volume's driver values
    vmjob.py read --opts O --case ID... [--folders J] [--keys F]    mount with O and the format's READER_OPTIONS; stat, read and getxattr all in each case's folder (rules.md section 3);
                                                      when that read-write open is refused, once more with `ro` (open_reader)
                                                      --keys: right after the mount, add every key of the keys file F
                                                      (<slug>.keys.json) with fsop.add_keys, as fsop.py crypt-dir added them at
                                                      build time, so encrypted objects read with their real names, contents and
                                                      symlink targets
    vmjob.py cycle --opts O --case ID...              mount read-write and unmount (each logged with --case): the driver's
                                                      mount after a host step (a trigger's .post.sh with `# after: mount`)
    vmjob.py steps --opts O --seed S --file F         mount, each step of the step file F (one JSON object per line:
                                                      {"case": [IDs], "argv": [...]}; `$MOUNT`, `$SEED` substituted, a leading
                                                      word is expanded, step_argv), each logged
                                                      with its cases and checked against the allow-list (formats.STEP_TOOLS);
                                                      then sync, umount. A crash step (`$FSOP crash MODE $MOUNT`, last) leaves
                                                      the volume mounted: no sync, no umount, and after the result line the VM is
                                                      powered off (sysrq o, no sync), the disk as a power cut leaves it
    vmjob.py hook --file F                            the format's dump, check or other_readers on the disks (Format.IN_VM), its value
                                                      in "result"; F: {"hook", "roles", "numbers", "volume"}
    vmjob.py replay --seed S --file F                 run the logged commands of F ({"case", "argv"} per line) in order, the
                                                      placeholders $MOUNT, $REPO and $TOOLS put back, each logged (MNT, SEED,
                                                      CONTENT set): one VM boot of a fixture's log (a logged crash step ends it
                                                      as above)

A case whose object is the volume (a state of the superblock) has a folder /cases/<ID>/ and no `subject`: its read is the mount. `read` says in
"used" how long it took from just before the open to the last read, and by how much the available memory fell.

Every command is logged by fixture-log.py into /job/vm.build.json (the VM's partial record, merged by the host), its paths written
with the placeholders $MOUNT (the mount point), $REPO and $TOOLS (fixture.md "Placeholders"). The result is one
line on stdout, `@@CORPUS-RESULT@@ <json>`: {"uname", "dmesg" (the kernel log, all lines), "record", "view", "volume", "words",
"error"}. The driver's values come from lstat, statx (btime, attributes), FS_IOC_GETFLAGS, FS_IOC_GETVERSION, FS_IOC_FSGETXATTR,
FS_IOC_FIEMAP (data and the xattr block), listxattr/getxattr, readlink, SEEK_DATA/SEEK_HOLE, statfs, FS_IOC_GETFSLABEL,
FS_IOC_GETFSUUID and /proc/self/mountinfo, and the format's entry_values and volume_values.
"""
import argparse
import ctypes
import fcntl
import errno
import hashlib
import json
import mmap
import os
import re
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent          # tools/corpus/phase2
sys.path.insert(0, str(HERE))
import formats  # noqa: E402

REPO = formats.REPO
COMMON = REPO / "tools" / "corpus" / "common"
sys.path.insert(0, str(COMMON))
import content as gen  # noqa: E402,F401
import fsop  # noqa: E402
from fixturelib import OPEN_MARK, iso_time as iso  # noqa: E402

DEV, MNT, REC = "/dev/vda", "/run/m", "/job/vm.build.json"
DEVNAME = "vda"
FMT = ENV_TSV = TOOLS = MTYPE = None            # set by setup()
WRITERS = {}                                    # {package: version}: the older writers of a build's design (--writer)
# the kernel's own lines when this VM is out of memory: never the volume's doing, whatever the design names
SHORTAGE = re.compile(r"[Oo]ut of memory(?:: Kill| and no killable)|oom-kill|page allocation failure|vmalloc error|[Uu]nable to allocate memory on node|memory allocation deadlock")
REFUSAL = None                                  # the text that a design says the driver refuses with (--refusal), or None
UNBROKEN = "/dev/vdb"                           # then: the volume before the break
Fatal = formats.Fatal


class Refused(Exception):
    """A command that opens the volume failed: the driver read it and refuses it."""


# What says that a failed open is not the driver's verdict on the volume: a driver, an option, a device or a target that is not there
CANNOT_RUN = (r"unknown filesystem type|[Uu]nknown parameter|[Uu]n(recognized|known) mount option|special device \S+ does not exist"
              r"|not a block device|unknown target type|target support missing|[Cc]annot allocate memory|not (built|compiled) in|[Bb]ad value for")
PLACES = {}                                     # what the logger writes as $MOUNT, $REPO, $TOOLS


def setup(fs, env=None, tools=None, mtype=None):
    """Load the format and make the environment every command of the boot runs with: the pinned packages of its environment file
    first on PATH, the format's VM_ENV."""
    global FMT, ENV_TSV, TOOLS, MTYPE
    FMT = formats.load(fs)
    ENV_TSV = Path(env or f"/opt/corpus/{FMT.ENV_FILE}")
    TOOLS = str(tools or ENV_TSV.parent)
    MTYPE = mtype or FMT.MOUNT_TYPE
    PLACES.update({"MOUNT": MNT, "REPO": str(REPO), "TOOLS": TOOLS})
    os.environ.update({f"FIXTURE_LOG_{k}": v for k, v in PLACES.items()})
    os.environ["PATH"] = "".join(f"{b}/sbin:{b}/bin:" for b in prefixes().values()) + "/usr/sbin:/usr/bin:/sbin:/bin"
    os.environ.update(FMT.VM_ENV)


def env_rows():
    """{row name: folder} of the environment file."""
    return {x[0]: x[2] for x in (line.split("\t") for line in ENV_TSV.read_text().splitlines()) if len(x) >= 3}


def prefixes(writers=None):
    """{package: its folder} of the format's packages, from the environment file (the root share has it): the pinned ones, or with
    `writers` ({package: version}) those packages' older releases."""
    rows = env_rows()
    want = {p: p for p in FMT.PACKAGES} if writers is None else {p: f"{p}@{v}" for p, v in writers.items()}
    for key in want.values():
        if key not in rows:
            raise Fatal(f"{ENV_TSV} has no {key} row")
    return {p: rows[key] for p, key in want.items()}


def tool_env():
    """The environment a format's tool runs with in the VM, as envlib.tool_env on the host."""
    return {**os.environ, "TZ": "UTC", **FMT.tool_env({p: Path(x) for p, x in prefixes().items()})}


def resolved(argv):
    """envlib.resolved in the VM: a program given by its bare name as its full path, except formats.STEP_TOOLS (mount, mkdir)."""
    argv = [str(a) for a in argv]
    n = formats.program(argv)
    return argv if "/" in argv[n] or argv[n] in formats.STEP_TOOLS else [*argv[:n], tool(argv[n]), *argv[n + 1:]]


TOOL_LIMIT = formats.TOOL_LIMIT   # --tool-limit


def run_tool(argv, cwd=None, shown=None):
    """envlib.run_tool, for a hook that runs in the VM (formats.Format.IN_VM)."""
    return formats.run_to_end(resolved(argv), TOOL_LIMIT, shown or argv, cwd=cwd, env=tool_env())


FS_IOC_GETFLAGS, FS_IOC_GETVERSION, FS_IOC_FSGETXATTR = 0x80086601, 0x80087601, 0x801C581F
FS_IOC_FIEMAP, FS_IOC_GETFSLABEL, FS_IOC_GETFSUUID = 0xC020660B, 0x81009431, 0x80111500
ENTRY_GROUPS = ("statx", "flags", "generation", "fsxattr", "fiemap", "fiemap_xattr")   # what a format's ENTRY_VALUES selects
STATX_ATTRS = [(0x4, "compressed"), (0x10, "immutable"), (0x20, "append"), (0x40, "nodump"), (0x800, "encrypted"),
               (0x1000, "automount"), (0x2000, "mount_root"), (0x100000, "verity"), (0x200000, "dax"), (0x400000, "write_atomic")]
XFLAGS = [(0x1, "realtime"), (0x2, "prealloc"), (0x8, "immutable"), (0x10, "append"), (0x20, "sync"), (0x40, "noatime"),
          (0x80, "nodump"), (0x100, "rtinherit"), (0x200, "projinherit"), (0x400, "nosymlinks"), (0x800, "extsize"),
          (0x1000, "extszinherit"), (0x2000, "nodefrag"), (0x4000, "filestream"), (0x8000, "dax"), (0x10000, "cowextsize"),
          (0x80000000, "hasattr")]
FIEMAP_FLAGS = [(0x1, "last"), (0x2, "unknown"), (0x4, "delalloc"), (0x8, "encoded"), (0x80, "data_encrypted"),
                (0x100, "not_aligned"), (0x200, "data_inline"), (0x400, "data_tail"), (0x800, "unwritten"), (0x1000, "merged"),
                (0x2000, "shared")]
ST_FLAGS = [(1, "rdonly"), (2, "nosuid"), (4, "nodev"), (8, "noexec"), (16, "synchronous"), (64, "mandlock"), (128, "write"),
            (256, "append"), (512, "immutable"), (1024, "noatime"), (2048, "nodiratime"), (4096, "relatime"), (8192, "nosymfollow")]


def names(v, table):
    out = [n for bit, n in table if v & bit]
    rest = v & ~sum(bit for bit, _ in table)
    return out + [f"unknown_0x{1 << i:x}" for i in range(64) if rest & (1 << i)]


# ---- logging ---------------------------------------------------------------------------------------------------------------------

def run(*argv, case=(), env=None):
    cmd = [sys.executable, str(COMMON / "fixture-log.py"), "--record", REC, "--on", "build-vm", "run"]
    for c in case:
        cmd += ["--case", c]
    r = subprocess.run(cmd + ["--"] + [str(a) for a in argv], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if r.returncode != 0:   # the ENOSPC mark from the whole output: the tail may have cut the line that says so (envlib.space_mark)
        mark = " [ENOSPC]" if re.search(r"No space left on device|ENOSPC|Errno 28", r.stdout) else ""
        raise RuntimeError(f"exit {r.returncode}: {' '.join(map(str, argv))}: {r.stdout.strip()[-300:]}{mark}")


def crashed():
    """True once a crash step ran (fsop.py crash wrote its marker): the boot ends with the volume still mounted."""
    return os.path.exists(fsop.CRASH_MARK)


def run_crash_then():
    """A `crash gdb` step's queued operation (fsop.py CRASH_THEN), run after the result line is out: the breakpoint of the host's
    gdb (gdbcut.py) stops the VM inside it and kills QEMU. When the breakpoint is never hit, the operation completes and the boot
    ends as a power cut."""
    if not os.path.exists(fsop.CRASH_THEN):
        return
    op = json.loads(Path(fsop.CRASH_THEN).read_text())
    try:
        sys.stdout.flush()
        os.fsync(1)
    except OSError:
        pass
    if op[0] == "symlink":
        os.symlink(op[1], op[2])


def power_off():
    """End the boot like a power cut: the result line is already out (flushed to the job share), nothing is synced or unmounted
    (sysrq o: kernel_power_off, no filesystem sync). The sleep is not reached when it works."""
    try:
        sys.stdout.flush()
        os.fsync(1)
    except OSError:
        pass
    try:
        with open("/proc/sysrq-trigger", "w") as f:
            f.write("o")
    except OSError:
        pass
    time.sleep(60)


def real_paths(text):
    """A logged argument with the placeholders ($MOUNT, $REPO, $TOOLS followed by / or the end) put back."""
    for k, v in PLACES.items():
        text = re.sub(re.escape("$" + k) + r"(?=[/\\]|$|[^\w])", lambda m, v=v: v, text)
    return text


def tool(name):
    """The full path of a packages' program (logged by its bare name where PATH finds it, else as $TOOLS/...): the older writer's in a
    build with one, else the pinned, else one of the format's TOOL_ROWS; Fatal when no row has it."""
    if name == "sh":
        return name
    rows = env_rows()
    for base in [*{**prefixes(), **prefixes(WRITERS)}.values(), *(rows.get(r, "") for r in FMT.TOOL_ROWS)]:
        for sub in ("sbin", "bin", "."):
            p = Path(base or "/nonexistent", sub, name)
            if p.is_file():
                return str(p)
    raise Fatal(f"{name}: no {ENV_TSV} row of {', '.join((*FMT.PACKAGES, *FMT.TOOL_ROWS))} has it")


def by_writer(argv):
    """A build's command by the design's older writer when its package has the program: the full path, so the log names it and
    replays it (PATH holds the pinned packages), with the format's writer_env. The general programs of formats.STEP_TOOLS stay the
    VM's: they are not the format's writer."""
    argv = [str(a) for a in argv]
    if WRITERS and argv[0] not in formats.STEP_TOOLS:
        old = {p: Path(x) for p, x in prefixes(WRITERS).items()}
        for base in old.values():
            for sub in ("sbin", "bin"):
                if argv[0] in (os.path.basename(argv[0]), str(base / sub / os.path.basename(argv[0]))) \
                        and (base / sub / os.path.basename(argv[0])).exists():
                    env = [f"{k}={v}" for k, v in FMT.writer_env(old).items()]
                    return (["env", *env] if env else []) + [str(base / sub / os.path.basename(argv[0]))] + argv[1:]
    return argv


def disk_name(n):
    """The VM's device of the fixture's disk <slug>-img<n>: /dev/vda, /dev/vdb, ..."""
    return "/dev/vd" + formats.disk_letters(n)


def mark_kernel_log(needed, mark=formats.KMSG_MARK):
    """Write `mark` into the kernel log; when that fails, an error if `needed` (an observation), else every line of the
    boot counts (a build under an old kernel: too strict, never silent)."""
    try:
        if not os.path.exists("/dev/kmsg"):
            os.mknod("/dev/kmsg", 0o600 | stat.S_IFCHR, os.makedev(1, 11))
        with open("/dev/kmsg", "w") as f:
            f.write(mark + "\n")
    except OSError as e:
        if needed:
            raise Fatal(f"/dev/kmsg: {e}: the kernel log's lines cannot be told from the boot's")


def check_case_folders(steps):
    """RuntimeError when the driver stored the folder of a case under another name than the step gave (msdos cuts it to 8
    characters): two cases would share it, and no later run would find it. A folder that is not there at all is not looked at."""
    top = f"{MNT}/cases"
    if FMT.NO_MOUNT or not os.path.isdir(top):
        return
    fd = os.open(top, os.O_RDONLY | os.O_DIRECTORY | os.O_NOATIME)   # an access time would be a write the build log does not have
    try:
        stored = set(os.listdir(fd))
    finally:
        os.close(fd)
    for name in sorted({n for s in steps for a in s for n in re.findall(rf"^{MNT}/cases/([^/]+)", a)}):
        if name not in stored and os.path.lexists(f"{top}/{name}"):
            raise RuntimeError(f"the driver stores /cases/{name} under another name ({', '.join(sorted(stored))[:200]}): the plug-in's "
                               "case_folder must give the name it keeps")


def step_argv(argv, seed):
    """A step's argv with $MOUNT, $SEED, $DEV and $DEV<N> substituted and a leading word ($CONTENT, $FSOP, $OPS, one of the
    format's) expanded; ValueError when not allowed."""
    argv = formats.case_steps(FMT, argv, MTYPE)
    argv = [re.sub(r"\$DEV([1-9][0-9]*)", lambda m: disk_name(int(m.group(1))), a) for a in argv]
    argv = [a.replace("$MOUNT", MNT).replace("$MNT", MNT).replace("$SEED", seed).replace("$DEV", DEV) for a in argv]
    if argv and argv[0].startswith("$"):
        if argv[0] in formats.WORDS:
            return [sys.executable, str(formats.word_script(argv[0], FMT.fs))] + argv[1:]
        real = FMT.step_argv(sys.modules[__name__], argv)
        if real is None:
            raise ValueError(f"step {argv[0]}: not a word of the engine or of {FMT.fs}")
        return by_writer(real)
    if not argv or os.path.basename(argv[0]) not in formats.STEP_TOOLS + tuple(FMT.STEP_TOOLS):
        raise ValueError(f"step not on the allow-list: {' '.join(argv)[:120]}")
    if argv[0] in ("mount", "umount"):
        rest = argv[1:]
        plain = [a for i, a in enumerate(rest) if not a.startswith("-") and not (i and rest[i - 1] in ("-o", "-t"))]
        if not FMT.NO_MOUNT and any(a not in (DEV, MNT) for a in plain):
            raise ValueError(f"mount or umount of something other than {DEV} at {MNT}: {' '.join(argv)}")
    return resolved(by_writer(argv))


def read_steps(path):
    out = []
    for n, line in enumerate(formats.lines(Path(path).read_text(encoding="utf-8")), 1):
        if line.strip() and not line.lstrip().startswith("#"):
            s = json.loads(line)
            if not isinstance(s.get("argv"), list):
                raise ValueError(f"{path}:{n}: no argv list")
            out.append(s)
    return out


def options(opts):
    return [x for x in (opts or "").split(",") if x]


def note(text):
    subprocess.run([sys.executable, str(COMMON / "fixture-log.py"), "--record", REC, "--on", "build-vm", "note", text], check=True,
                   stdout=subprocess.DEVNULL)


def registered(mtype):
    """Whether the kernel has the driver. mount(8) says "unknown filesystem type" for any ENODEV, and a driver that is there gives that too when a
    disk of the volume is missing (XFS without its realtime disk): its own answer then, not the environment's."""
    try:
        return mtype in Path("/proc/filesystems").read_text().split()
    except OSError:
        return False


def open_volume(opts, logged=True, case=()):
    """Open (mount) the volume with the format's commands: logged for a build, after the mark that starts the boot (replay.recipe),
    else quietly: when one of them fails, what the ones before it opened is closed again, and it is Refused, or Fatal when its
    output or the kernel log says that this kernel or environment cannot open such a volume (CANNOT_RUN, and the format's). Quietly it
    returns what the commands printed."""
    printed = ""
    argvs = FMT.open_commands(DEV, MNT, MTYPE, opts)
    if logged:
        note(f"{OPEN_MARK}the volume is opened by the next {len(argvs)} command(s)")
        for argv in argvs:
            run(*resolved(by_writer(argv)), case=case)
        return
    for n, argv in enumerate(argvs):
        r = subprocess.run(resolved(argv), capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            alive()
            if n:
                close_volume(logged=False)
            said = f"exit {r.returncode}: {' '.join(argv)}: {(r.stdout + r.stderr).strip()[-300:]}"
            log = kernel_log()
            start = next((i for i, line in enumerate(log) if formats.KMSG_MARK in line), -1)
            why = [x for x in (r.stdout + r.stderr).splitlines() + log[start + 1:]
                   if re.search("|".join(p for p in (CANNOT_RUN, FMT.CANNOT_RUN) if p), x) and not ("unknown filesystem type" in x and registered(MTYPE))]
            short = next((x for x in log[start + 1:] if SHORTAGE.search(x)), None)
            if short:
                raise Fatal(f"this VM is out of memory, which says nothing about the volume: {short.strip()[:200]} ({said})")
            if why and REFUSAL and all(REFUSAL in x for x in why):
                unbroken_opens(opts)
                raise Refused(said)
            if why:
                raise Fatal(f"this environment cannot open the volume, which says nothing about the volume: {why[0].strip()[:200]} ({said})")
            raise Refused(said)
        printed += r.stdout + r.stderr
    return printed


def unbroken_opens(opts):
    """Open the volume before the break and close it again: this VM can, so the text that it gave for the broken one is that volume's doing. Fatal
    when it cannot. Read-only, as the last try of a reader run is."""
    global DEV, REFUSAL
    kept = DEV, REFUSAL
    DEV, REFUSAL = UNBROKEN, None
    try:
        open_volume([o for o in opts if o not in ("rw", "ro")] + ["ro"], logged=False)
        close_volume(logged=False)
    except (Refused, Fatal) as e:
        raise Fatal(f"this environment cannot open the unbroken volume either, so its refusal says nothing about the broken one: {e}")
    finally:
        DEV, REFUSAL = kept


# what mount(8) prints when it mounted read-only after the driver refused the read-write mount (EROFS, EACCES)
FELL_BACK = re.compile(r"mounted read-only|mounting read-only")


# the line of a driver that shut a volume down without an option that says so (XFS; ext4 shows `shutdown`)
SHUT_DOWN = re.compile(r"Shutting down filesystem|[Ff]ilesystem has been shut down")


def super_options():
    """The superblock options the driver reports for the mount, as bytes, from /proc/self/mountinfo; None when the mount is not there. Read
    as bytes: a text read of procfs can come back empty in the VM."""
    with open("/proc/self/mountinfo", "rb") as f:
        for line in f.read().split(b"\n"):
            left, _, right = line.partition(b" - ")
            if left.split()[4:5] == [os.fsencode(MNT)]:
                return right.split()[2].split(b",")
    return None


def read_only():
    """Whether the mounted volume takes no write any more: the mount's flag, or ext4's emergency state (errors=remount-ro from v6.15 on),
    which leaves the flag alone and shows as an option."""
    return bool(os.statvfs(MNT).f_flag & os.ST_RDONLY) or b"emergency_ro" in (super_options() or [])


def shut_down():
    """Whether the driver gave the volume up: every later access fails."""
    log = kernel_log()
    start = next((i for i, x in enumerate(log) if formats.KMSG_MARK in x), -1)
    return b"shutdown" in (super_options() or []) or any(SHUT_DOWN.search(x) for x in log[start + 1:])


def open_reader(opts):
    """Open the volume for the reader run: (True when it can be written, True when only a read-only open is allowed, why). The second
    is record-format section 7's `read-only-only`: the read-write open is refused, or falls back in mount(8), and one with `ro`
    works, or the driver itself opens it read-only. The lines of a refused read-write open stand before formats.READ_ONLY_MARK in the
    kernel log. Refused when both are. A format or design that opens read-only is asked nothing more."""
    if FMT.NO_MOUNT or FMT.READ_ONLY or "ro" in opts:
        open_volume(opts, logged=False)
        return False, False, None
    try:
        said = open_volume(opts, logged=False)
        if not FELL_BACK.search(said):
            only = read_only()
            return not only, only, "the read-write open came up read-only" if only else None
        close_volume(logged=False)   # its log lines mix the two mounts: the read-only one is made again after the mark
        why = said.strip()[-300:]
    except Refused as e:
        why = str(e)
    mark_kernel_log(True, formats.READ_ONLY_MARK)
    open_volume([o for o in opts if o != "rw"] + ["ro"], logged=False)
    return False, True, why


def kernel_log():
    return subprocess.run(["dmesg"], capture_output=True, text=True, errors="replace").stdout.splitlines()


def close_volume(logged=True, case=()):
    for argv in FMT.close_commands(DEV, MNT):
        run(*resolved(by_writer(argv)), case=case) if logged else subprocess.run(resolved(argv), capture_output=True)


def run_hook(job):
    """A dump, check or other_readers hook of the format in this boot (Format.IN_VM); job: {"hook", "roles" of the other disks,
    "numbers" (dump), "volume" (check)}."""
    me, img = sys.modules[__name__], Path(DEV)
    others = [(Path(disk_name(n)), role) for n, role in enumerate(job["roles"], 1)]
    try:
        if job["hook"] == "dump":
            return FMT.dump(me, img, others, job["numbers"], Path("/job/dump.cmds"))
        if job["hook"] == "check":
            return FMT.check(me, img, others, job["volume"])
        return [run_tool(argv) for argv in FMT.other_readers(me, img, others)]
    finally:
        if FMT.NO_MOUNT or os.path.ismount(MNT):
            close_volume(logged=False)


def end_steps(sync):
    """After a boot's last step: sync and close, unless a crash step leaves the volume open (the boot ends in power_off) or a step
    closed it."""
    if crashed() or not (FMT.NO_MOUNT or os.path.ismount(MNT)):
        return
    # a volume the driver remounted read-only (errors=remount-ro after an ext4_error, a journal abort): no sync, EROFS
    if sync and not FMT.NO_MOUNT and not os.statvfs(MNT).f_flag & os.ST_RDONLY:
        run("sync", "-f", MNT)
    close_volume()


# ---- the driver's values ---------------------------------------------------------------------------------------------------------

libc = ctypes.CDLL(None, use_errno=True)
SYS_GETDENTS64 = 217   # x86_64
FOLDER_LIMIT = 4_000_000   # entries of one folder (--folder-limit, a design's "folder_limit"): the largest built one has 1,680,000


# ---- where the job is ------------------------------------------------------------------------------------------------------------

WHERE, PULSE = Path("/job/where.json"), Path("/job/pulse.json")   # read by the host (envlib.run_until) while the job runs (--watch)
STEP = {"at": "start", "object": None, "op": None}   # at: start, open, access, close, result
SKIP = {}        # {(object, op): word}: accesses that an earlier run did not come back from (--skip)
WATCH = None     # the memory shared with watch(): its first 8 bytes count
TAINT_DIE = 1 << 7   # /proc/sys/kernel/tainted: the kernel has had an oops
DIED = 0         # that bit before the job began


PASSED = [0.0]   # when the last step or tick was
COUNT = [0, None]   # the steps so far, and the open file that tainted() reads
STEPS_WRITTEN = 20_000   # later steps are written once a second only, by watch(): a volume of millions of objects


class Stopped(Exception):
    """The job ends at `at` (a copy of STEP), its volume left open."""

    def __init__(self, what):
        super().__init__(what)
        self.at = dict(STEP)


class Stuck(Stopped):
    """One access that does not end, though the kernel lets a signal end it."""


class Crashed(Stopped):
    """The kernel had an oops: nothing more is touched, a lock may be held for good."""


def tainted():
    try:
        COUNT[1] = COUNT[1] or os.open("/proc/sys/kernel/tainted", os.O_RDONLY)
        return int(os.pread(COUNT[1], 32, 0)) & TAINT_DIE
    except (OSError, ValueError, AttributeError):
        return 0


def alive():
    if tainted() != DIED:
        raise Crashed(f"the kernel crashed at {STEP['at']}" + (f" of {STEP['object']} ({STEP['op']})" if STEP["object"] else ""))


def step(at, obj=None, op=None):
    """Say what is done next, before it is done: `obj` the view path (or case) and `op` the operation, as a view's `errors` name them. Crashed when the
    step before it ended in an oops. A plug-in that reads by itself calls it too (vm.step), and asks skipped()."""
    alive()
    STEP.update(at=at, object=obj, op=op)
    PASSED[0] = time.monotonic()
    if WATCH is not None:
        tick()
        COUNT[0] += 1
        said = json.dumps({**STEP, "uname": os.uname().release}).encode()
        if COUNT[0] <= STEPS_WRITTEN:
            WHERE.write_bytes(said)
        else:
            WATCH[8:12 + len(said)] = struct.pack("<I", len(said)) + said


def tick():
    """The access goes on (another part of a folder or a file)."""
    PASSED[0] = time.monotonic()
    if WATCH is not None:
        WATCH[:8] = struct.pack("<Q", struct.unpack("<Q", WATCH[:8])[0] + 1)


def skipped(obj, op):
    """The word (`HANGS`, `CRASHES`) that stands for an access which an earlier run did not come back from, or None."""
    return SKIP.get((obj, op))


class NotAgain(OSError):
    """An access of SKIP: not made. `said` is its name in a view's `errors`."""

    def __init__(self, said, path):
        super().__init__(errno.EIO, f"an earlier run did not come back from it ({said})", path)
        self.said = said


def access(shown, op, fn, *a, **k):
    """fn(*a), the operation `op` on the object that a view shows as `shown`."""
    if skipped(shown, op):
        raise NotAgain(skipped(shown, op), shown)
    step("access", shown, op)
    return fn(*a, **k)


def family(pid):
    """`pid` and the processes under it, the youngest last."""
    parents = {}
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                parents.setdefault(int((d / "stat").read_text().rsplit(")", 1)[1].split()[1]), []).append(int(d.name))
            except (OSError, ValueError, IndexError):
                pass
    out = [pid]
    for p in out:
        out += [x for x in sorted(parents.get(p, [])) if x != os.getpid()]
    return out


def held(pid):
    """Where a process is in the kernel: {"command", "state", "frames"}."""
    d, said = Path("/proc", str(pid)), {}
    try:
        said["command"] = (d / "comm").read_text().strip()
        said["state"] = (d / "stat").read_text().rsplit(")", 1)[1].split()[0]
        said["frames"] = re.findall(r"\] (?:\? )?([\w.]+)\+0x", (d / "stack").read_text())[:12]
    except (OSError, IndexError):
        pass
    return said


class Pulse:
    """Whether a job goes on. `count` (its steps, and the bytes that calls returned to it and its commands) moves, or `read` does, the bytes that the driver
    read from the disks: one call may read gigabytes before it returns, as a readdir over the empty blocks of a huge folder. Without a move of `count`,
    `read` stands for progress up to `room` bytes only: a driver that reads the same blocks for ever hangs."""

    def __init__(self, room):
        self.room, self.beats, self.count, self.read, self.mark = room, 0, None, 0, 0

    def goes_on(self, count, read):
        on = count != self.count or read != self.read and read - self.mark <= self.room
        if count != self.count:
            self.mark = read
        self.count, self.read = count, read
        self.beats += on
        return on


def io_of(text):
    """(bytes and calls of read and write, bytes read from disks) of a /proc/PID/io."""
    n = {k: int(v) for k, v in (x.split(": ") for x in text.splitlines())}
    return sum(n[k] for k in ("rchar", "wchar", "syscr", "syscw")), n.get("read_bytes", 0)


def disk_bytes():
    """The size of the VM's disks together."""
    return sum(int(p.read_text()) * 512 for p in Path("/sys/class/block").glob("vd*/size"))


def watch():
    """Start the process that says each second whether the job goes on (Pulse), and after 10 s without a sign where in the kernel
    the youngest of its processes is. The host decides what that means. Returns the function that ends it."""
    global WATCH
    WATCH = mmap.mmap(-1, 1 << 20)
    me, child = os.getpid(), os.fork()
    if child:
        def end():
            os.kill(child, signal.SIGKILL)
            os.waitpid(child, 0)
        return end
    since, at, pulse = 0, [], Pulse(2 * disk_bytes())
    try:
        while os.getppid() == me:
            count, read, procs = struct.unpack("<Q", WATCH[:8])[0], 0, family(me)
            for p in procs:
                try:
                    calls, disk = io_of(Path(f"/proc/{p}/io").read_text())
                    count, read = count + calls, read + disk
                except (OSError, KeyError, ValueError):
                    pass
            since, at = (0, []) if pulse.goes_on(count, read) else (since + 1, at)
            if since >= 10:
                at = held(procs[-1])
            size = struct.unpack("<I", WATCH[8:12])[0]
            if size:
                WHERE.write_bytes(WATCH[12:12 + size])
            tmp = PULSE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"count": pulse.beats, "held": at or None}))
            tmp.rename(PULSE)
            time.sleep(1)
    finally:
        os._exit(0)


ENDLESS = {}   # {folder: said} of each EndlessFolder: a plug-in's read_case may take it for an error of the driver's


class EndlessFolder(OSError):
    """A folder whose listing does not end. `said` is its name in a view's `errors`: the observer's word, no errno of the driver's."""

    def __init__(self, said, path):
        super().__init__(f"{said}: {os.fsdecode(path)}")
        self.said = said
        ENDLESS[text_raw(os.fsencode(path)[len(os.fsencode(MNT)):] or b"/")[0]] = said


def getdents(path):
    """The bytes that each getdents64 call on the folder returns, as the C library's readdir makes them. os.scandir hides `.` and `..`, so it would never
    come back from a driver that returns only those, for ever."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        buf = ctypes.create_string_buffer(32768)
        while True:
            n = libc.syscall(ctypes.c_long(SYS_GETDENTS64), ctypes.c_int(fd), buf, ctypes.c_size_t(len(buf)))
            if n < 0:
                e = ctypes.get_errno()
                raise OSError(e, os.strerror(e), path)
            if not n:
                return
            tick()
            yield buf.raw[:n]
    finally:
        os.close(fd)


def list_folder(path):
    """[(name bytes, d_type)] of a folder in the driver's order, without `.` and `..`. OSError when the driver refuses any of it, EndlessFolder when it
    returns more than FOLDER_LIMIT entries, or in one call what an earlier call returned (the names, their inodes and their positions: it goes round):
    never a part of the list."""
    out, seen, count = [], set(), 0
    for raw in getdents(path):
        key = hashlib.sha1(raw).digest()
        if key in seen:
            raise EndlessFolder("ENTRIES_REPEAT", path)
        seen.add(key)
        at = 0
        while at < len(raw):
            ino, _, length, kind = struct.unpack_from("<QqHB", raw, at)
            name = raw[at + 19:at + length].split(b"\0")[0]
            at += length
            count += 1
            if ino and name not in (b".", b".."):   # readdir skips inode 0 too
                out.append((name, kind))
        if count > FOLDER_LIMIT:
            raise EndlessFolder(f"OVER_{FOLDER_LIMIT}_ENTRIES", path)
    return out


def statx(path):
    buf = ctypes.create_string_buffer(256)
    if libc.statx(-100, os.fsencode(path), 0x100, 0xFFF, buf) != 0:  # AT_FDCWD, AT_SYMLINK_NOFOLLOW, STATX_BASIC_STATS|BTIME
        raise OSError(ctypes.get_errno(), "statx")
    b = buf.raw
    mask, blksize, attrs = struct.unpack_from("<IIQ", b, 0)
    blocks, attrs_mask = struct.unpack_from("<QQ", b, 48)
    bsec, bnsec = struct.unpack_from("<qI", b, 80)
    rmaj, rmin = struct.unpack_from("<II", b, 128)
    return {"btime": iso(bsec, bnsec) if mask & 0x800 else None, "blksize": blksize, "blocks": blocks,
            "attributes": names(attrs & attrs_mask, STATX_ATTRS), "rdev": [rmaj, rmin]}


def ioctl_u(fd, req, size, fmt):
    return struct.unpack(fmt, fcntl.ioctl(fd, req, bytes(size)))


FIEMAP_BATCH = 4096
FIEMAP_MAX = 65536   # the observer's cap: a block map that loops maps 2^30 blocks, each its own extent


class TooManyExtents(Exception):
    pass


def fiemap(fd, xattr=False):
    """The extents FS_IOC_FIEMAP reports, read FIEMAP_BATCH at a time; TooManyExtents past FIEMAP_MAX."""
    flags = 0x2 if xattr else 0x0
    out, start = [], 0
    while True:
        buf = bytearray(struct.pack("<QQIIII", start, 0xFFFFFFFFFFFFFFFF - start, flags, 0, FIEMAP_BATCH, 0)
                        + bytes(56 * FIEMAP_BATCH))
        fcntl.ioctl(fd, FS_IOC_FIEMAP, buf)
        got = struct.unpack_from("<I", buf, 20)[0]
        last = False
        for i in range(got):
            lo, ph, ln = struct.unpack_from("<QQQ", buf, 32 + 56 * i)
            fl = struct.unpack_from("<I", buf, 32 + 56 * i + 40)[0]
            out.append({"logical": lo, "physical": ph, "length": ln, "flags": names(fl, FIEMAP_FLAGS)})
            last = bool(fl & 0x1)
            start = lo + ln
        if len(out) > FIEMAP_MAX:
            raise TooManyExtents()
        if got < FIEMAP_BATCH or last or not got:
            return out


def holes_of(path, size):
    """The file's [offset, length] holes; a block device (a logical volume) has none, and refuses the question. ENXIO says that no data follows; any
    other error is the driver's refusal of the file, not a hole."""
    out, fd, pos = [], os.open(path, os.O_RDONLY), 0
    try:
        if stat.S_ISBLK(os.fstat(fd).st_mode):
            return out
        while pos < size:
            try:
                data = os.lseek(fd, pos, os.SEEK_DATA)
            except OSError as e:
                if e.errno != errno.ENXIO:
                    raise
                data = size
            if data > pos:
                out.append([pos, data - pos])
            if data >= size:
                break
            pos = os.lseek(fd, data, os.SEEK_HOLE)
    finally:
        os.close(fd)
    return out


def data_ranges(holes, size):
    """The [offset, length] ranges of [0, size) outside `holes` (sorted, as holes_of gives them), in offset order."""
    out, pos = [], 0
    for off, ln in holes:
        if off > pos:
            out.append([pos, off - pos])
        pos = max(pos, off + ln)
    if pos < size:
        out.append([pos, size - pos])
    return out


def preallocated(fd, size):
    """The [offset, length] ranges of [0, size) that FIEMAP calls unwritten; [] where the driver has no FIEMAP of the file or refuses it (the view's FIEMAP
    value says that)."""
    try:
        extents = fiemap(fd)
    except (OSError, TooManyExtents):
        return []
    return [[e["logical"], min(e["length"], size - e["logical"])] for e in extents if "unwritten" in e["flags"] and e["logical"] < size]


def within(ranges, others):
    """The parts of the [offset, length] `ranges` that lie in one of `others`, in offset order."""
    return sorted([max(a, c), min(a + b, c + d) - max(a, c)] for a, b in ranges for c, d in others if max(a, c) < min(a + b, c + d))


def pieces(size, holes, skip, unwritten):
    """What is read of a file, as (offset, length, in a hole) in offset order: the data ranges, and the preallocated parts of the holes, at most
    PREFIX_MAX bytes of those. SEEK_HOLE calls a preallocated range a hole without reading it, and the driver may refuse it, or give other than zeros."""
    quiet, left = [], PREFIX_MAX
    for off, ln in within(within(holes, unwritten), data_ranges(sorted(skip), size)):
        if left > 0:
            quiet.append((off, min(ln, left), True))
            left -= ln
    return sorted([*((off, ln, False) for off, ln in data_ranges(sorted([*holes, *skip]), size)), *quiet])


CONTENTS = {}   # view --contents: {"files": {path: {"size", "ranges"} or null}}, what each file must hold, null: no such file (contents.py); empty: not asked
CONTENT_PROBLEMS = []   # what the files hold instead


def expected_content(path, size):
    """What the file at the view's path must hold: {"size", "ranges"}. One that no command of the log names: zeros."""
    zeros = [{"offset": 0, "length": size, "kind": "zero"}] if size else []
    return CONTENTS["files"].get(path) or {"size": size, "ranges": zeros}


def undefined(path, size):
    """The [offset, length] ranges of the file whose bytes nobody promises: neither read into its hash nor compared."""
    return [[r["offset"], r["length"]] for r in expected_content(path, size)["ranges"] if r["kind"] == "undefined"] if CONTENTS else []


def ranges_of(path, real, size, holes=()):
    """{"ranges"} for the `content` of a view line, when every byte of the file at `real` (or the device) is what it must be; else {}, and
    the difference is among CONTENT_PROBLEMS, which observe.py takes for unexpected. {} when the fixture has no ranges."""
    if not CONTENTS:
        return {}
    want = expected_content(path, size)
    bad = (None, f"the size is {size}, and the build made it {want['size']}") if want["size"] != size else \
        gen.file_difference(real, size, want["ranges"], holes)
    if bad:
        CONTENT_PROBLEMS.append(f"content of {path}" + (f" at {bad[0]}" if bad[0] is not None else "") + f": {bad[1]}")
    return {} if bad else {"ranges": want["ranges"]}


def content_of(path, size, skip=()):
    """{"sha256", "holes"} (fixture.md section 4): the holes by SEEK_DATA/SEEK_HOLE, and the SHA-256 of the bytes of the data
    ranges, in offset order. A hole is never read, so a 16 TiB sparse file hashes as fast as its data; a file without holes hashes
    its whole content. A preallocated range is read all the same (pieces): what is not zeros there is data and no hole. `skip`: more
    ranges to leave out (undefined). OSError when the driver refuses any of it, or ends the file before its size (without a number:
    EUNKNOWN): a hash never stands for bytes that were not read."""
    holes = holes_of(path, size)
    h, written = hashlib.sha256(), []
    with open(path, "rb") as f:
        for off, ln, hole in pieces(size, holes, skip, preallocated(f.fileno(), size)):
            f.seek(off)
            while ln > 0:
                chunk = f.read(min(1 << 20, ln))
                if not chunk:
                    raise OSError(f"{path}: the file ends {ln} bytes before the end of its data at {off + ln}")
                if not hole or chunk.count(0) != len(chunk):
                    h.update(chunk)
                    if hole:
                        written.append([off, len(chunk)])
                off += len(chunk)
                ln -= len(chunk)
                tick()
    return {"sha256": h.hexdigest(), "holes": within(holes, data_ranges(sorted(written), size))}


PREFIX_MAX = 1 << 28   # the most that prefix_of reads of one file: a break can give a file a size that reading alone would not end


def prefix_of(path, size, holes=(), skip=()):
    """(the `content_prefix` of a view line (fixture.md section 4), the OSError that ended the reading or None): the file's bytes from offset 0,
    one call after the other, up to the first error, the first range of `skip` (undefined) or PREFIX_MAX. `holes`: those that SEEK_HOLE named,
    none when the seek was refused; they are not read."""
    end = min([size, PREFIX_MAX, *(off for off, ln in skip if ln)])
    holes = [[off, min(ln, end - off)] for off, ln in holes if off < end]
    h, at, error, written = hashlib.sha256(), 0, None, []
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            for off, ln, hole in pieces(end, holes, (), preallocated(fd, end)):
                at = off
                while at < off + ln:
                    chunk = os.pread(fd, min(1 << 20, off + ln - at), at)
                    if not chunk:
                        raise OSError(f"{path}: the file ends at {at}")
                    if not hole or chunk.count(0) != len(chunk):
                        h.update(chunk)
                        if hole:
                            written.append([at, len(chunk)])
                    at += len(chunk)
                    tick()
            at = end
        finally:
            os.close(fd)
    except OSError as e:
        error = e
    holes = within(holes, data_ranges(sorted(written), end))
    return {"bytes": at, "sha256": h.hexdigest(), "holes": [[off, min(ln, at - off)] for off, ln in holes if off < at]}, error


def errno_name(e):
    if isinstance(e, (EndlessFolder, NotAgain)):
        return e.said
    return errno.errorcode.get(e.errno, f"E{e.errno}") if e.errno is not None else "EUNKNOWN"


def text_raw(raw):
    """(text, hex) of bytes the driver gives as text (a target, a label): the hex is None for valid UTF-8; else the text is for display
    only (U+FFFD for what cannot be decoded) and the hex goes beside it, under the key with `_raw` behind it (fixture.md section 4)."""
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError:
        return raw.decode("utf-8", "replace"), raw.hex()


def xattr_keys(raws):
    """{name bytes: (key, name_raw)}, sorted, for the attribute names of one object. A UTF-8 name is its own key, name_raw None. Any other
    name is shown as a path is (U+FFFD for what cannot be decoded) and has its bytes in hex, which alone say what the name is; a text
    another name of the object already has gets the hex behind it."""
    out, taken = {}, set()
    for raw in raws:
        try:
            out[raw] = (raw.decode("utf-8"), None)
            taken.add(out[raw][0])
        except UnicodeDecodeError:
            pass
    for raw in sorted(set(raws) - set(out)):
        key = raw.decode("utf-8", "replace")
        while key in taken:
            key += f" [{raw.hex()}]"
        taken.add(key)
        out[raw] = (key, raw.hex())
    return dict(sorted(out.items(), key=lambda x: x[1][0]))


def object_type(st):
    """A view's `type` of a stat result."""
    return {stat.S_IFREG: "file", stat.S_IFDIR: "dir", stat.S_IFLNK: "symlink", stat.S_IFCHR: "chardev", stat.S_IFBLK: "blockdev",
            stat.S_IFIFO: "fifo", stat.S_IFSOCK: "socket"}.get(stat.S_IFMT(st.st_mode), "other")


OPENED_BY = ("seek", "read", "open")   # the calls of entry that open the object: their ENOKEY is the open's


def entry(rel, errors=None, looked=None, kind=0):
    """One view line. `looked`: what the walk's lstat of the object gave (looked_at), None when it made none; `kind`: the d_type of its
    folder's entry. `errors` ({operation: errno name}, from the walk: `readdir`) collects every call the driver refused
    for this object: the key is the operation (`lstat`, `statx`, `listxattr`, `getxattr:<name>`, `readlink`, `open`, `read`,
    `seek`, `readdir`, the ioctl's name, `FS_IOC_FIEMAP:xattr`), the values that call would give stay null, and the walk goes
    on. An encrypted file whose key is not loaded cannot be opened (fs/crypto/hooks.c fscrypt_file_open): its `open` is ENOKEY,
    whichever call opened it first (the seek, the read or the open for the ioctls), and its content and ioctl fields are null. ENOKEY
    from any other call is no error: the rest (statx, xattr names, a link's target, a folder's names) is what the driver shows without the key."""
    errors = dict(errors or {})

    shown = text_raw(rel)[0]

    def guard(op, fn):
        try:
            return access(shown, op, fn)
        except OSError as e:
            if e.errno != errno.ENOKEY:
                errors[op] = errno_name(e)
            elif op in OPENED_BY:
                errors.setdefault("open", "ENOKEY")
            return None
        except TooManyExtents:   # not the driver's refusal: the observer stops past FIEMAP_MAX extents
            errors[op] = f"OVER_{FIEMAP_MAX}_EXTENTS"
            return None

    p = os.fsencode(MNT) + rel if rel != b"/" else os.fsencode(MNT)
    line = {"path": shown}
    name_raw = text_raw(os.path.basename(rel))[1]
    if name_raw is not None:   # the path cannot show this name exactly: its bytes
        line["name_raw"] = name_raw
    st = guard("lstat", looked or (lambda: os.lstat(p)))
    t = "other" if st is None else object_type(st)
    if st is not None and DT_TYPES.get(kind, t) != t:   # the folder's entry says another type than the inode
        line["entry_type"] = DT_TYPES[kind]
    sx = (guard("statx", lambda: statx(p)) if st is not None else None) or {}
    line.update({"type": t, "size": st and st.st_size,
                 "mode_octal": st and "0%o" % st.st_mode, "owner": st and {"uid": st.st_uid, "gid": st.st_gid},
                 "nlink": st and st.st_nlink, **({"object": st and st.st_ino} if FMT.OBJECT_NUMBERS else {}),
                 "mtime": st and iso(*divmod(st.st_mtime_ns, 10 ** 9)), "atime": st and iso(*divmod(st.st_atime_ns, 10 ** 9)),
                 "ctime": st and iso(*divmod(st.st_ctime_ns, 10 ** 9)), "btime": sx.get("btime")})
    xa = {}
    listed = (guard("listxattr", lambda: os.listxattr(p, follow_symlinks=False)) if st is not None else None) or []
    for raw, (key, name_raw) in xattr_keys([os.fsencode(n) for n in listed]).items():
        v = guard(f"getxattr:{key}", lambda: os.getxattr(p, raw, follow_symlinks=False))
        xa[key] = None if v is None else {"bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
        if name_raw is not None:
            xa[key] = {"name_raw": name_raw, **(xa[key] or {"bytes": None, "sha256": None})}
    line["xattrs"] = xa or None
    line["target"], target_raw = (guard("readlink", lambda: text_raw(os.readlink(p))) if t == "symlink" else None) or (None, None)
    if target_raw is not None:
        line["target_raw"] = target_raw
    line["content"] = None
    if t == "file":
        holes = guard("seek", lambda: holes_of(p, st.st_size))
        if holes is not None:
            line["content"] = guard("read", lambda: content_of(p, st.st_size, undefined(line["path"], st.st_size)))
            if line["content"]:
                line["content"].update(guard("read", lambda: ranges_of(line["path"], p, st.st_size, line["content"]["holes"])) or {})
        refused = {errors.get("seek"), errors.get("read")} - {None, "HANGS", "CRASHES"}   # not where the driver did not come back
        if line["content"] is None and refused:   # read on: "a prefix, then an error" is another answer than "nothing"
            got = guard("read", lambda: prefix_of(p, st.st_size, holes or (), undefined(line["path"], st.st_size)))
            if got:
                line["content_prefix"] = got[0]
                if got[1] is not None and got[1].errno != errno.ENOKEY:
                    errors.setdefault("read", errno_name(got[1]))
    line["category"] = "driver-created" if line["path"] in FMT.DRIVER_CREATED else "ordinary"
    pre, want = FMT.fs + ":", FMT.ENTRY_VALUES
    sc = {}
    if "statx" in want:
        sc.update({pre + "statx_attributes": sx.get("attributes"), pre + "blocks": sx.get("blocks"), pre + "blksize": sx.get("blksize"),
                   pre + "rdev": sx.get("rdev") if t in ("chardev", "blockdev") else None})
    for group, keys in (("flags", ("flags",)), ("generation", ("generation",)),
                        ("fsxattr", ("xflags", "projid", "fsx_extsize", "fsx_nextents", "fsx_cowextsize")),
                        ("fiemap", ("fiemap",)), ("fiemap_xattr", ("fiemap_xattr",))):
        if group in want:
            sc.update({pre + k: None for k in keys})
    fd = guard("open", lambda: os.open(p, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)) if t in ("file", "dir") else None
    try:   # an ioctl on a device node or fifo would reach the device, and a symlink cannot be opened
        if fd is not None:
            if "flags" in want:
                fl = guard("FS_IOC_GETFLAGS", lambda: ioctl_u(fd, FS_IOC_GETFLAGS, 8, "<Q")[0])
                sc[pre + "flags"] = None if fl is None else names(fl & 0xFFFFFFFF, FMT.INODE_FLAGS)
            if "generation" in want:
                gen_ = guard("FS_IOC_GETVERSION", lambda: ioctl_u(fd, FS_IOC_GETVERSION, 8, "<Q")[0])
                sc[pre + "generation"] = None if gen_ is None else gen_ & 0xFFFFFFFF
            fsx = guard("FS_IOC_FSGETXATTR", lambda: ioctl_u(fd, FS_IOC_FSGETXATTR, 28, "<IIIII8x")) if "fsxattr" in want else None
            if fsx is not None:
                xf, ext, nex, proj, cow = fsx
                sc.update({pre + "xflags": names(xf, XFLAGS), pre + "projid": proj, pre + "fsx_extsize": ext,
                           pre + "fsx_nextents": nex, pre + "fsx_cowextsize": cow})
            if "fiemap" in want:
                sc[pre + "fiemap"] = guard("FS_IOC_FIEMAP", lambda: fiemap(fd))
            if "fiemap_xattr" in want:
                sc[pre + "fiemap_xattr"] = guard("FS_IOC_FIEMAP:xattr", lambda: fiemap(fd, xattr=True))
        sc.update(FMT.entry_values(sys.modules[__name__], p, t, fd, guard))
    finally:
        if fd is not None:
            os.close(fd)
    line.update(sc)
    line["errors"] = errors or None
    return line


def nokey(fn):
    """fn(), or None when the kernel refuses for want of an encryption key (ENOKEY)."""
    try:
        return fn()
    except OSError as e:
        if e.errno == errno.ENOKEY:
            return None
        raise


DT_UNKNOWN, DT_DIR, DT_LNK = 0, 4, 10
DT_TYPES = {1: "fifo", 2: "chardev", DT_DIR: "dir", 6: "blockdev", 8: "file", DT_LNK: "symlink", 12: "socket", 14: "chardev"}   # 14: a whiteout, whose inode is a chardev


def looked_at(rel):
    """(the lstat of an object or None, a function that gives it again or raises what the driver said): made once, for the walk and for its line."""
    try:
        st = access(text_raw(rel)[0], "lstat", os.lstat, os.fsencode(MNT) + rel)
    except OSError as e:
        said = e

        def again():
            raise said
        return None, again
    return st, lambda: st


def walk():
    """Every entry's view line; a directory that the driver refuses to list, or whose list does not end, gets `readdir` in its errors, and the walk goes
    on. Of a folder first the folders (and links to one), then the rest, each in the driver's order. The inode says what is a folder, whatever the entry
    says; the entry's d_type counts only where the driver refuses the inode."""
    base = os.fsencode(MNT)
    rels, refused, todo = [(b"/", None, 0)], {}, [b""]
    while todo:
        rel = todo.pop()
        try:
            found = access(text_raw(rel or b"/")[0], "readdir", list_folder, base + rel)
        except OSError as e:
            if e.errno != errno.ENOKEY:
                refused[rel or b"/"] = errno_name(e)
            continue
        folders, rest = [], []
        for name, kind in found:
            r = rel + b"/" + name
            st, again = looked_at(r)
            link = stat.S_ISLNK(st.st_mode) if st else kind == DT_LNK
            folder = os.path.isdir(base + r) if link else stat.S_ISDIR(st.st_mode) if st else kind == DT_DIR
            (folders if folder else rest).append(((r, again, kind), link))
        rels += [x for x, _ in folders + rest]
        todo += [x[0] for x, link in reversed(folders) if not link]
    lines = []
    rels.reverse()
    while rels:   # each lstat is let go with its line: a volume may have millions of entries
        r, looked, kind = rels.pop()
        lines.append(entry(r, {"readdir": refused[r]} if r in refused else None, looked, kind))
    return lines


def read_text(p):
    """The text of a /sys or /proc file of the driver's, None when it cannot be read: a kernel or a state without it, no answer about the volume's bytes."""
    try:
        return Path(p).read_text().strip()
    except OSError:
        return None


def volume_ioctl(fd, req, size):
    """The ioctl's bytes, None where the driver has no such ioctl."""
    try:
        return fcntl.ioctl(fd, req, bytes(size))
    except OSError as e:
        if e.errno in (errno.ENOTTY, errno.EOPNOTSUPP):
            return None
        raise


def volume():
    """The mounted volume's record: label and uuid (the generic ioctls; null where the driver has none), statfs, the mount options
    the driver reports, then the format's volume_values (which may also give a label or uuid). A label that the driver refuses to give
    is null, with the errno name under `<fs>:label_error`."""
    step("access", "volume", "statfs")
    s = os.statvfs(MNT)
    fd = os.open(MNT, os.O_RDONLY)
    try:
        try:
            b, label_error = volume_ioctl(fd, FS_IOC_GETFSLABEL, 256), None
        except OSError as e:   # the driver's refusal of the label it found on the disk: an answer about the volume, not the end of its view
            b, label_error = None, errno_name(e)
        label, label_raw = text_raw(b.split(b"\0")[0]) if b is not None else (None, None)
        u = volume_ioctl(fd, FS_IOC_GETFSUUID, 17)
        raw = u[1:1 + u[0]].hex() if u is not None else None
        uuid = f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}" if raw and len(raw) == 32 else raw
    finally:
        os.close(fd)
    pre = FMT.fs + ":"
    v = {"label": label or None, **({"label_raw": label_raw} if label_raw else {}), "uuid": uuid}
    if label_error:
        v[pre + "label_error"] = label_error
    v.update({pre + "statfs_" + k: x for k, x in (
        ("bsize", s.f_bsize), ("frsize", s.f_frsize), ("blocks", s.f_blocks), ("bfree", s.f_bfree), ("bavail", s.f_bavail),
        ("files", s.f_files), ("ffree", s.f_ffree), ("namemax", s.f_namemax), ("flags", names(s.f_flag, ST_FLAGS)))})
    opts = super_options()
    if opts is None:  # once seen as a silent null in the second fixture and not reproduced: fail loudly instead
        raise RuntimeError(f"the view mount {MNT} is not in /proc/self/mountinfo: {Path('/proc/self/mountinfo').read_bytes()[-500:]!r}")
    opts = [text_raw(o) for o in opts]
    v[pre + "mount_options"] = [text for text, _ in opts]
    if any(raw for _, raw in opts):
        v[pre + "mount_options_raw"] = [raw or text.encode("utf-8").hex() for text, raw in opts]
    given = FMT.volume_values(sys.modules[__name__])
    if "label" in given:   # the format's own label, whose bytes only the format knows
        v.pop("label_raw", None)
    v.update(given)
    return v


READ = set()     # the path of every object the reader run took up, in the view's form; with a "/" behind it a folder that holds itself, not entered again
FOLDERS = {}     # {case: the names that its folders under /cases can have, --folders}
CONTEXT = {}     # {case: [names in its folder]}: read last, their errors are not the case's (a design's "context")
LATER = []       # (case, path) of what read_subject left for the end
LIMIT = 60       # seconds for the read of one case


def read_objects(todo, elsewhere=(), subject=None):
    """Read each path of `todo` and all below it: stat, the data ranges of a file (a hole is never read: a 16 TiB sparse file), a
    link's target, a folder's names, every xattr. The OSErrors of what the driver refuses, in order; one ends nothing. `elsewhere`: paths
    not to enter. A name without its key (ENOKEY) is no error, as in the view, except for the `subject`."""
    errors, todo = [], [(p, frozenset()) for p in reversed(todo)]
    while todo:
        p, above = todo.pop()
        shown = text_raw(os.fsencode(p)[len(MNT):])[0]
        READ.add(shown)

        def attempt(fn, *a, **k):
            try:
                op = {"content_of": "read", "list_folder": "readdir"}.get(fn.__name__, fn.__name__)   # as a view's `errors` call it
                return access(shown, op + (f":{a[1]}" if fn is os.getxattr else ""), fn, *a, **k)
            except OSError as e:
                if fn is os.listxattr and e.errno == errno.ENOTSUP:   # no xattrs in this volume (SquashFS says so for a folder)
                    return
                if e.errno != errno.ENOKEY or p == subject:
                    errors.append(e)

        st = attempt(os.lstat, p)
        if st is None:
            continue
        if stat.S_ISREG(st.st_mode):
            attempt(content_of, p, st.st_size)
        elif stat.S_ISLNK(st.st_mode):
            attempt(os.readlink, p)
        names = [os.fsdecode(n) for n, _ in attempt(list_folder, p) or []] if stat.S_ISDIR(st.st_mode) else []
        for n in attempt(os.listxattr, p, follow_symlinks=False) or []:
            attempt(os.getxattr, p, n, follow_symlinks=False)
        if (st.st_dev, st.st_ino) in above:
            READ.add(shown + "/")
        else:
            above |= {(st.st_dev, st.st_ino)}
            todo += [(f"{p}/{n}", above) for n in sorted(names, reverse=True) if f"{p}/{n}" not in elsewhere]
    return errors


def use_folders(folders):
    """--folders of a reader run: {case: the names that its folders can have}. FMT.case_folder then gives the name that the open volume has,
    so that a plug-in's read_case that looks for /cases/<case_folder> finds a folder that still has an older name of the case (a disk's bytes
    never change, names.tsv has the new ID); without such a folder on the volume the plug-in's own name."""
    FOLDERS.update(folders)
    own = getattr(FMT.case_folder, "own", FMT.case_folder)

    def case_folder(case, mtype):
        here = [n for n in FOLDERS.get(case) or () if os.path.lexists(f"{MNT}/cases/{n}")]
        return here[0] if here else own(case, mtype)
    case_folder.own = own
    FMT.case_folder = case_folder


def case_dirs(case):
    """The case's folders on the open volume, as paths; when it has none, the one that a case named today would have."""
    dirs = [f"{MNT}/cases/{n}" for n in FOLDERS.get(case) or [FMT.case_folder(case, MTYPE)]]
    return [d for d in dirs if os.path.lexists(d)] or dirs[:1]


def read_subject(case):
    """Read everything in a case's folders, each `subject` first (also one that the folder does not list); without a subject the volume is the object, and the mount
    was its read. OSError, the first one, when the driver refuses any of it; the rest is read all the same. What the design calls the
    case's context waits for read_context."""
    errors = []
    for folder in case_dirs(case):
        if not stat.S_ISDIR(os.lstat(folder).st_mode):
            raise NotADirectoryError(errno.ENOTDIR, "the case's folder is none", folder)
        context, subject = [f"{folder}/{n}" for n in CONTEXT.get(case, [])], f"{folder}/subject"
        LATER.extend((case, p) for p in context)
        try:
            os.lstat(subject)
            first = [subject]
        except FileNotFoundError:
            first = []
        except OSError:   # read_objects meets it again
            first = [subject]
        errors += read_objects(first, context, subject) + read_objects([folder], [*first, *context])
    if errors:
        raise errors[0]
    return "reads-as-valid"


def read_context():
    """Read what read_subject left, after every case's word and the volume's state are known. Its kernel lines stand behind formats.CONTEXT_MARK."""
    if LATER:
        mark_kernel_log(True, formats.CONTEXT_MARK)
    for case, p in LATER:
        limited(case, read_objects, [p])


class Used:
    """What a run takes from its start on: the time, and the largest fall of the machine's available memory."""

    def __init__(self, every=0.02):
        self.least = self.at_first = self.available()
        self.start, self.over = time.monotonic(), threading.Event()
        self.look = threading.Thread(target=self.watch, args=(every,), daemon=True)
        self.look.start()

    @staticmethod
    def available():
        """/proc/meminfo's MemAvailable in KiB, None for a kernel without it."""
        m = re.search(r"^MemAvailable:\s*(\d+)", Path("/proc/meminfo").read_text(), re.M)
        return int(m[1]) if m else None

    def watch(self, every):
        while self.least is not None and not self.over.wait(every):
            self.least = min(self.least, self.available())

    def end(self):
        """{"seconds", "memory_mb"} up to now."""
        took = time.monotonic() - self.start
        self.over.set()
        self.look.join()
        if self.least is None:
            return {"seconds": round(took, 2)}
        return {"seconds": round(took, 2), "memory_mb": round((self.at_first - min(self.least, self.available())) / 1024, 1)}


def limited(case, fn, *a):
    """fn(*a), or Fatal when it takes longer than the time one case has (--case-limit)."""
    def over(*_):
        if time.monotonic() - PASSED[0] > LIMIT / 2:   # one access all that time, and the kernel let the signal through
            raise Stuck(f"no end of {STEP['at']} {STEP['object']} ({STEP['op']}) in {time.monotonic() - PASSED[0]:.0f} s")
        raise Fatal(f"the read of {case} took more than {LIMIT} s, {len(READ)} objects into this boot: a loop, or a folder that needs a longer "
                    "$CORPUS_CASE_LIMIT")
    old = signal.signal(signal.SIGALRM, over)
    signal.alarm(LIMIT)
    try:
        return fn(*a)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


# ---- commands --------------------------------------------------------------------------------------------------------------------

def device_nodes():
    """Put the kernel's own /dev (every disk, loop and device-mapper node) over the tmpfs with /dev/vda to /dev/vdd that the VM's
    init.sh leaves when the kernel has mounted devtmpfs before it. A kernel without devtmpfs (before v2.6.32) keeps the tmpfs."""
    top = [line.split()[2] for line in Path("/proc/mounts").read_text().splitlines() if line.split()[1] == "/dev"][-1:]
    if top == ["tmpfs"] and re.search(r"\bdevtmpfs$", Path("/proc/filesystems").read_text(), re.M):
        subprocess.run(["mount", "-t", "devtmpfs", "dev", "/dev"], check=True, capture_output=True)


def arguments():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "build", "view", "read", "cycle", "steps", "replay", "hook"])
    ap.add_argument("--fs", required=True)
    ap.add_argument("--env")
    ap.add_argument("--tools")
    ap.add_argument("--plugins")
    ap.add_argument("--type")
    ap.add_argument("--writer", action="append", default=[], help="PACKAGE=VERSION: an older writer of a build")
    ap.add_argument("--opts", default="")
    ap.add_argument("--missing", default="", help="Format.missing, comma-separated")
    ap.add_argument("--as-given", action="store_true", help="view: open with --opts as they are, not with the format's view_options of them")
    ap.add_argument("--seed", default="")
    ap.add_argument("--case", action="append", default=[])
    ap.add_argument("--file")
    ap.add_argument("--context", type=json.loads, default={}, help='read: {"<case>": ["<name in its folder>"]}, read last, without a say in its word')
    ap.add_argument("--folders", type=json.loads, default={}, help='read: {"<case>": [the names that its folder under /cases can have]}')
    ap.add_argument("--case-limit", type=int, default=LIMIT, help="read: seconds for one case")
    ap.add_argument("--tool-limit", type=int, default=TOOL_LIMIT, help="hook: seconds for one run of a tool")
    ap.add_argument("--folder-limit", type=int, default=FOLDER_LIMIT, help="view, read: a folder with more entries has no end")
    ap.add_argument("--watch", action="store_true", help="view, read: write what the job is at to /job/where.json, and its pulse to /job/pulse.json")
    ap.add_argument("--skip", type=json.loads, default=[], help='view: [{"object", "op", "word"}], accesses that an earlier run did not come back from: not made, an error of the object')
    ap.add_argument("--refusal", help="view, read: the text that the driver refuses the volume with, though a tired VM gives it too: believed when the volume "
                                      "before the break, /dev/vdb, opens in the same VM")
    ap.add_argument("--contents", help="view: a file with what each file must hold, {\"files\": {path: {\"size\", \"ranges\"}}}")
    ap.add_argument("--keys", help="a keys file whose keys are added right after the mount (view, read)")
    return ap


def main():
    try:
        socket.sethostname("corpus-vm")
    except OSError:
        pass
    a = arguments().parse_args()
    print("@@CORPUS-RESULT@@ " + json.dumps(job(a), ensure_ascii=False))
    if crashed() and a.cmd in ("steps", "replay"):
        run_crash_then()   # crash gdb: the operation the host's debugger cuts (the VM is killed inside it)
        power_off()   # the end of a crash step: no sync, no umount
    return 0


def leave():
    """Close the volume of a view or a reader run, unless the job stopped at an access of it."""
    if not isinstance(sys.exc_info()[1], Stopped) and tainted() == DIED:
        step("close")
        close_volume(logged=False)


def job(a):
    """One command on the disks that are there now: its result object. vmbatch.py runs many in one boot, each in a process of its own."""
    global LIMIT, FOLDER_LIMIT, TOOL_LIMIT, DIED, REFUSAL
    FOLDER_LIMIT, TOOL_LIMIT, DIED, REFUSAL = a.folder_limit, a.tool_limit, tainted(), a.refusal
    SKIP.update({(x["object"], x["op"]): x["word"].upper() for x in a.skip})
    unwatch = watch() if a.watch else None
    res = {"uname": os.uname().release, "record": None, "view": None, "volume": None, "words": None, "volume_word": None, "read_write": None, "also": {}, "read": [], "missing": [], "used": None, "refused": False, "crash": None, "stuck": None, "endless": {}, "over": {}, "result": None,
           "error": None}
    opts = options(a.opts)
    try:
        if a.plugins:
            os.environ["CORPUS_PLUGINS"] = a.plugins
        device_nodes()
        setup(a.fs, a.env, a.tools, a.type)
        WRITERS.update(w.split("=", 1) for w in a.writer)
        FMT.missing = tuple(int(n) for n in a.missing.split(",") if n)
        triggers = REPO / "catalog" / a.fs / "triggers"   # case data
        mark_kernel_log(a.cmd in ("view", "read", "hook"))
        if a.cmd == "prepare":
            open_volume(opts)
            run("mkdir", f"{MNT}/cases")
            run("sync", "-f", MNT)
            close_volume()
        elif a.cmd == "build":
            open_volume(opts)
            env = dict(os.environ, MNT=MNT, SEED=a.seed, CONTENT=f"{sys.executable} {COMMON / 'content.py'}")
            for c in a.case:
                run("bash", triggers / f"{c}.sh", case=[c], env=env)
            run("sync", "-f", MNT)
            close_volume()
        elif a.cmd == "steps":
            steps = read_steps(a.file)
            argvs = [step_argv(s["argv"], a.seed) for s in steps]   # every step checked before the first runs
            open_volume(opts)
            env = dict(os.environ, MNT=MNT, SEED=a.seed, CONTENT=f"{sys.executable} {COMMON / 'content.py'}")
            for s, argv in zip(steps, argvs):
                run(*argv, case=s.get("case") or [], env=env)
            if not crashed():
                check_case_folders(argvs)
            end_steps(sync=True)
        elif a.cmd == "replay":
            env = dict(os.environ, MNT=MNT, SEED=a.seed, CONTENT=f"{sys.executable} {COMMON / 'content.py'}")
            for s in read_steps(a.file):
                run(*[real_paths(str(x)) for x in s["argv"]], case=s.get("case") or [], env=env)
            if not FMT.NO_MOUNT:   # else the log's own last commands closed it
                end_steps(sync=False)
        elif a.cmd == "cycle":
            open_volume(opts, case=a.case)
            close_volume(case=a.case)
        elif a.cmd == "view":
            if a.contents:
                CONTENTS.update(json.loads(Path(a.contents).read_text(encoding="utf-8")))
            step("open")
            open_volume(opts if a.as_given else FMT.view_options(opts), logged=False)
            try:
                step("access", None, "view")
                if a.keys:
                    res["keys_added"] = fsop.add_keys(MNT, a.keys)
                res["view"], res["volume"] = FMT.view(sys.modules[__name__], a.seed)
                if CONTENTS:
                    shown = {x["path"] for x in res["view"]}
                    unlisted = tuple(f.rstrip("/") + "/" for f in [*ENDLESS, *(o for o, op in SKIP if op == "readdir")])   # the folder's own error says that its entries are not shown
                    lost = sorted(p for p, x in CONTENTS["files"].items() if x and p not in shown and not p.startswith(unlisted))
                    CONTENT_PROBLEMS.extend(f"content of {p}: the design says that there is no such file" for p, x in CONTENTS["files"].items() if x is None and p in shown)
                    res["content"] = CONTENT_PROBLEMS + [f"content of {p}: the build made this file, and the view has no line of it" for p in lost]
            finally:
                leave()
        elif a.cmd == "read":
            words, LIMIT = {}, a.case_limit
            CONTEXT.update(a.context)
            use_folders(a.folders)
            used = Used()
            try:
                step("open")
                writable, only, res["read_write"] = open_reader(FMT.reader_options(opts))
            except Refused:
                words = {c: "refuses" for c in a.case}
                res["volume_word"], res["used"] = "refuses", used.end()
            else:
                try:
                    if a.keys:
                        res["keys_added"] = fsop.add_keys(MNT, a.keys)
                    for c in a.case:
                        try:
                            step("access", c, "read")
                            ENDLESS.clear()
                            words[c] = limited(c, FMT.read_case, sys.modules[__name__], c)
                            if not isinstance(words[c], str):   # (word, the other words that hold)
                                words[c], res["also"][c] = words[c][0], list(words[c][1])
                        except OSError:
                            words[c] = "error-on-access"
                            if not FMT.NO_MOUNT and not os.path.lexists(case_dirs(c)[0]):
                                res["missing"].append(c)   # observe tells the volume's loss from a folder the build never made
                        rounds = [at for at, said in ENDLESS.items() if said == "ENTRIES_REPEAT"]
                        if rounds and words[c] == "error-on-access":   # no error of the driver's: its list goes round
                            words[c], res["endless"][c] = "hangs", {"at": "access", "object": rounds[0], "op": "readdir", "said": "ENTRIES_REPEAT"}
                        res["over"].update({at: said for at, said in ENDLESS.items() if said != "ENTRIES_REPEAT"})   # our limit: nobody knows whether the list ends
                    res["used"], res["volume_word"] = used.end(), "reads-as-valid"
                    word = None
                    if not FMT.NO_MOUNT and shut_down():
                        word = "error-on-access"
                    elif only or writable and read_only():   # opened read-only, or went read-only on access
                        word = "read-only-only" if only else "goes-read-only"
                    if word:
                        res["volume_word"] = word
                        for c, w in words.items():   # a case's own worse word stands, with this one beside it
                            if w not in ("reads-as-valid", word) and word not in res["also"].get(c, []):
                                res["also"].setdefault(c, []).append(word)
                        words = {c: (word if w == "reads-as-valid" else w) for c, w in words.items()}
                    read_context()
                    res["read"] = sorted(READ)
                finally:
                    leave()
            res["words"] = words
        elif a.cmd == "hook":
            res["result"] = run_hook(json.loads(Path(a.file).read_text(encoding="utf-8")))
        if a.cmd in ("view", "read"):
            alive()
    except Exception as e:  # reported to the host in the result line
        res["error"] = f"{type(e).__name__}: {e}"
        res["refused"] = isinstance(e, Refused)
        res["crash"], res["stuck"] = e.at if isinstance(e, Crashed) else None, e.at if isinstance(e, Stuck) else None
    if a.cmd in ("view", "read"):
        STEP.update(at="result", object=None, op=None)
    if unwatch:
        unwatch()
        WHERE.write_text(json.dumps({**STEP, "uname": os.uname().release}))
    res["dmesg"] = kernel_log()
    if os.path.exists(REC):
        res["record"] = json.loads(Path(REC).read_text())
    return res


if __name__ == "__main__":
    sys.exit(main())

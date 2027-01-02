"""What the Phase 2 engine (this folder: envlib, prepare, build, observe, vmjob; tools/corpus/common/replay.py) needs to know about
one format. `Format` holds every hook with its default; a format's `.claude/skills/corpus-<fs>/scripts/phase2.py` subclasses it,
overrides what differs and ends with `FORMAT = <Class>()`. load(fs) returns that object. ext4's file is the model.

The same file is loaded on the host and inside the build VM, so it imports nothing that is not on both (fcntl only inside a VM
hook). The first argument of a hook says where it runs: `el` is envlib (the host), `vm` is vmjob (inside the build VM).

The format's tally part is not a hook: tools/corpus/common/tally_<fs>.py, found by name (tally.py).
Python 3.9+, standard library only.
"""
import importlib.util
import datetime
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import exposes

HERE = Path(__file__).resolve().parent
REPO = next((p for p in HERE.parents if (p / "tools" / "corpus" / "common").is_dir()), HERE.parents[2])


# The programs a VM step or a source step may run, so a fixture's log can be translated into a writer's calls; a format adds its own
# (Format.STEP_TOOLS). sleep: a wait the driver needs (ext4's kmmpd notices a read-only remount after its interval).
STEP_TOOLS = ("mkdir", "mv", "rm", "rmdir", "ln", "truncate", "setfattr", "chattr", "setfacl", "touch", "chown", "chmod", "mknod",
              "mkfifo", "fallocate", "sync", "mount", "umount", "sleep")
# The words a VM step or a source step may start with instead: the content generator, the shared file system calls (fsop.py), and the
# format's own scripts/ops.py for calls neither has.
WORDS = ("$CONTENT", "$FSOP", "$OPS")

INODE_FLAGS = [  # linux include/uapi/linux/fs.h FS_*_FL, as FS_IOC_GETFLAGS reports them
    (0x1, "secrm"), (0x2, "unrm"), (0x4, "compr"), (0x8, "sync"), (0x10, "immutable"), (0x20, "append"), (0x40, "nodump"),
    (0x80, "noatime"), (0x100, "dirty"), (0x200, "comprblk"), (0x400, "nocomp"), (0x800, "encrypt"), (0x1000, "index"),
    (0x2000, "imagic"), (0x4000, "journal_data"), (0x8000, "notail"), (0x10000, "dirsync"), (0x20000, "topdir"),
    (0x40000, "huge_file"), (0x80000, "extent"), (0x100000, "verity"), (0x200000, "ea_inode"), (0x400000, "eofblocks"),
    (0x800000, "nocow"), (0x2000000, "dax"), (0x10000000, "inline_data"), (0x20000000, "projinherit"), (0x40000000, "casefold"),
    (0x80000000, "reserved")]


# Written into the VM's kernel log right before a job touches the disks: the lines before it are the boot's own (envlib.kernel_problems)
KMSG_MARK = "corpus-job: the job starts here"
CLOCK_SLACK = 60   # seconds by which the VM's clock may differ from the host's
READ_ONLY_MARK = "corpus-job: the read-write open was refused, now read-only"   # vmjob.py read
CONTEXT_MARK = "corpus-job: what follows is read as context"   # vmjob.py read_context
# A case's folder in a step's path, by the ID of the case when the design was written (Format.case_folder)
CASE_PATH = re.compile(r"(?<=/cases/)[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]{3,}(?![\w.-])")


class Fatal(Exception):
    pass


def skills():
    """The folder of the skills (CORPUS_PLUGINS: another one, tests only)."""
    return Path(os.environ.get("CORPUS_PLUGINS") or REPO / ".claude" / "skills")


def word_script(word, fs):
    """The script a step's first WORD stands for."""
    if word == "$OPS":
        return skills() / f"corpus-{fs}" / "scripts" / "ops.py"
    return REPO / "tools" / "corpus" / "common" / {"$CONTENT": "content.py", "$FSOP": "fsop.py"}[word]


def disk_letters(n):
    """The letters of the Linux disk name of the VM's disk `n`, from 0: a to z, then aa, ab, ..."""
    out = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(ord("a") + r) + out
    return out


class Format:
    # ---- names and the environment -------------------------------------------------------------------------------------------
    fs = None                   # the catalog's name; load() sets it
    REFERENCE_READER = "linux"  # whose answers expect.py takes and names; another name for a format whose reference reader is not Linux
    ENV_FILE = None             # the environment file in /opt/corpus; None: env-<fs>.tsv
    PACKAGES = ()               # the env.tsv rows whose tools go on PATH (<prefix>/sbin, <prefix>/bin), on the host and in the VM;
    #                             the first is the dependency a dump's `tool` names
    DUMP_TOOL = ()              # (name, version) of a dump program of the plug-in itself, which no row of env.tsv has; then PACKAGES may be empty
    READERS_TABLE = None        # the script of the plug-in that writes readers.tsv, where readers-table.py does not
    TOOL_ROWS = ()              # more env.tsv rows whose programs steps, the dump and the checker may use, not on PATH, and among
    #                             the dependencies only when it formats a disk (ext4: quota; udf: genisoimage). A program of neither PACKAGES nor these rows does not run
    TAGS = {}                   # {package: "{}"}: how a version is written as a release tag, where it is not "v{}"

    def tool_env(self, prefixes):
        """Variables every tool runs with besides PATH and TZ=UTC; prefixes: {package: its pinned folder (Path)}."""
        return {}

    def writer_env(self, prefixes):
        """Variables an older writer's commands get, in the logged argv; prefixes: {package: folder} of the selected ones."""
        return {}

    def tool_version(self, el, package):
        """The version of the selected `package` for the build record; the env.tsv row's."""
        return el.row(package)[0]

    PLAIN_FLAGS = {}            # {format tool: flags that choose nothing}, left out where a log's format command is read as the
    #                             configuration (fixturelib.log_configuration)

    # ---- making the image (host) ---------------------------------------------------------------------------------------------
    START_SIZE = 1 << 20        # the first size `auto` tries
    FORMAT_ENV = {}             # variables of the logged format command: a pinned format time
    FORMAT_ENV_NAMES = ()       # the variables a design's configuration.format_env may set for it (glibc's MALLOC_PERTURB_, a tool's own)

    def devices(self, cfg):
        """The fixture's other disks, <slug>-img1, -img2, ... in order: [{"role", "size", "format": [tool, args...] or absent}]."""
        return cfg.get("devices") or []

    # The <n> of the fixture's disks <slug>-img<n> that are built but not attached in the boots of this job or in the host's runs on its
    # files (a design's `"missing": true` of a device; always the last ones): view_options, replayed_options, reader_options and the
    # check, dump and view hooks read it. The host's and the VM's jobs set it; () at a build.
    missing = ()

    def format_argv(self, tool, args):
        """The format command; `$IMG` is the image, `$IMG<N>` another disk, `$SRC` the source tree."""
        named = any(re.search(r"\$IMG(?![0-9])", str(a)) for a in args)
        return [tool, *args] + ([] if named else ["$IMG"])

    def device_format_argv(self, tool, args, path, size):
        return [tool, *args, path]

    def geometry(self, el, img):
        """The choices a too-small size silently changes, as a dict a 1 GiB format is compared by; None: a size is good when the
        format command succeeds."""
        return None

    # ---- steps ---------------------------------------------------------------------------------------------------------------
    STEP_TOOLS = ()             # programs a VM step may run besides STEP_TOOLS above
    HOST_TOOLS = ()             # programs a host step may run on the unmounted disks
    IMG_ALIASES = {}            # {"$JIMG": 1}: another name of `$IMG1` in host steps
    POKE_DISKS = None           # the disk numbers `$POKE` may write; None: any

    def step_argv(self, vm, argv):
        """A VM step that starts with a `$WORD` of the format: its real argv, ValueError when not allowed, None: not known."""
        return None

    def device_name(self, arg):
        """The view's path of a volume that a step names by its device ($CONTENT write /dev/VG/LV: "/VG/LV"), None for another word. With
        DISK_WRITES, a disk is "/@disk" (the image) or "/@disk<N>", as a step or the log names it: $IMG, $DEV, /dev/vda, <slug>-img0.dd.
        /dev/vda<N>, the block device that the driver makes of partition N of the image, is that partition's path in the listing, "/<N>"."""
        part = self.DISK_WRITES and re.fullmatch(r"/dev/vda(\d+)", arg)
        if part:
            return f"/{part[1]}"
        disk = self.DISK_WRITES and re.fullmatch(r"\$(?:IMG|DEV)(\d*)|/dev/vd([a-z])|(?:.*[/\\])?[^/\\]+-img(\d+)\.dd", arg)
        if disk:
            n = ord(disk[2]) - ord("a") if disk[2] else int(disk[1] or disk[3] or 0)
            return f"/@disk{n or ''}"
        m = re.fullmatch(r"/dev/(?!mapper/|disk/)([^/]+/[^/]+)", arg) if self.NO_MOUNT else None
        return f"/{m[1]}" if m else None

    def inside(self, commands, fx):
        """The listing of what is inside a target without files (partition tables, LVM2): {view path: {"start": bytes into the disk,
        "length": bytes, "type": the table's word for it, ...}} as the build made it, or None for a format with a file tree. `commands`: the
        argvs of the log (of the design's steps, placeholders and all, when prepare checks them); `fx`: the design, whose
        configuration.sector_size says the sector size. Each value may be None or left out; a further key is a scoped key of the view
        ("partitions:name"), "start" and "type" are the view's "<fs>:start" and "<fs>:type", and "length" its "size". written.py compares
        them with the view. With DISK_WRITES, an entry with start and length has the content of those bytes of a disk (the image, or
        "disk": <n> for <slug>-img<n>), as the content writer left them, whether a step wrote them to the disk or to the
        partition's own block device (/dev/vda<N>, listed as "/<N>"); "content": None says that it has none to compare. A plug-in whose
        view has objects that the listing does not name sets INSIDE_IS_ALL = False."""
        return None

    def content_steps(self, argv):
        """CONTENT_STREAM 2: what a command of the format's own (ops.py, lvcreate) does to the bytes of files or volumes, as a list of
        contents.py's operations on paths of the view; `argv` as a design's step has it, or the log without `env` and `python3`. [] for
        a command that changes none; a change nobody names shows as a difference when the view is made."""
        return []

    def host_argv(self, el, argv, step, img):
        """A host step that starts with a `$WORD` of the format: its real argv, el.Fatal when not allowed, None: not known."""
        return None

    def check_host_tool(self, el, tool, argv, step, img, loop, first):
        """el.Fatal when a host step may not run `tool`; returns variables to run it with. loop: the disk a `$LOOPDEV` step has
        as @LOOP@ (else None); first: it is the design's first step."""
        if tool not in self.HOST_TOOLS:
            raise el.Fatal(f"host step not on the allow-list ({', '.join(self.HOST_TOOLS)}): {' '.join(argv)[:120]}")
        return {}

    # ---- the driver (inside the VM) ------------------------------------------------------------------------------------------
    MOUNT_TYPE = None           # mount -t; None: fs. A design's configuration.mount_type names another (FAT: msdos)
    NO_MOUNT = False            # the volume is not one mounted tree (LVM): open_commands and close_commands activate it, and `view`
    #                             and `read_case` are the format's own; no boot makes /cases
    CONTENT_STREAM = 1          # the content generator's stream (content.py) that new builds write. 2: also, every byte of every file is
    #                             accounted for by the view's content.ranges (contents.py). ext4 has 1: its images were built with it
    READ_ONLY = False           # the driver cannot write: no boot makes /cases, a design has no VM steps. A design's
    #                             configuration.read_only says so for one fixture
    READER_OPTIONS = ()         # added to the build's mount options for the reader run (rules.md section 3): ("ro",) or none
    DRIVER_CREATED = ("/",)     # paths the format tool or the driver makes on its own: the view's category driver-created
    ENTRY_VALUES = ()           # which values every entry gets, of vmjob.ENTRY_GROUPS: statx, flags, generation, fsxattr, fiemap,
    #                             fiemap_xattr
    INODE_FLAGS = INODE_FLAGS   # the names of FS_IOC_GETFLAGS's bits
    VM_ENV = {}                 # variables every command in the VM runs with besides PATH
    KERNEL_PROBLEMS = None      # required: regex of the driver's warning and error lines in the kernel log, in the driver's own
    #                             spelling (ext4: `EXT4-fs error`, LVM: `device-mapper: `); a line it misses goes unreported
    CANNOT_RUN = None           # regex of the output or kernel log lines that say this kernel or environment cannot open such a
    #                             volume at all (SquashFS: `compression\. This is not supported`), so its refusal is no reader word;
    #                             the engine adds what is the same for every format (vmjob.CANNOT_RUN)
    EDIT_TOOLS = r"poke\.py|[\w-]*edit\.py"   # regex of the names of the host programs that edit an image's bytes. Those that end a build log are the damage:
    #                             undamaged.py takes the volume before them to judge the repair of one that the reader refuses
    REPLAY_LINES = None         # regex of the kernel log lines that say the driver replays a log (XFS: `Starting recovery`): one of
    #                             them in the boot of view_options, or in the reader's when replayed_options gave None, stops observe
    DISK_WRITES = False         # the content writer writes at byte offsets of a disk, and what is inside (`inside`) has those bytes
    INSIDE_IS_ALL = True        # `inside` names every object of the view; False: the view may have more (hidden LVs)
    CASE_FOLDERS = True         # every case has /cases/<ID>, made by the build: a case the log never makes one for fails observe.
    #                             False: such a case is a state of the volume, and its reader word is the mount's own
    OBSERVED_VOLUME = ()        # keys of the view's volume record that the observation keeps too, under `volume` (UDF:
    #                             `udf:write_allowed`, beside a reader word that does not say it); none: it has no `volume`
    VOLUME_RECOUNTED = ()       # keys of the view's volume record that a repair may change and nothing is lost: counts, the record of errors, whether a log was
    #                             replayed (ext4: `ext4:sysfs_errors_count`). `<key>.<part>` is one part of an object, `<key>.<part>:<item>` one item of a
    #                             list in it (`xfs:geometry.flags:quota`); a path that neither the record nor REGISTRY knows is an error. Every other value of the record that differs after a repair, the
    #                             label and UUID too, makes the checker word `fix-discards-data`; the free counts of statfs are left out for every format
    OBJECT_NUMBERS = True       # st_ino names the object on the disk. False (FAT: a counter of the mount): the view has no `object`

    def case_folder(self, case, mtype):
        """The name that a folder /cases/<ID> has on a volume opened as `mtype`, the ID where the driver keeps it as it is. Design
        steps always write `/cases/<ID>`; the engine puts this name there. `case` may be an older name of a case: a step keeps the names its
        image was built with, and fixturelib.case_folder gives all that a case can have. Different for every case of a fixture, also when case is
        ignored (FAT as msdos: 8 characters, lower case)."""
        return case

    def case_lines(self, lines, case, folder):
        """The view lines that carry `case`, compared before and after the checker's repair: what is under /cases/<folder>/, else
        the folder itself (a case that is a state of the volume). Asked once for each folder that the case can have. A format with a `view` of its own names its lines here."""
        return [x for x in lines if x["path"].startswith(f"/cases/{folder}/")] or [x for x in lines if x["path"] == f"/cases/{folder}"]

    def dump_paths(self, text):
        """The view paths of the objects that the dump `text` lists as entries of their folders. In a folder that the reader refused, a name that is new after the
        checker's repair is no loss when it is one of these: the damaged image held it. None by default, and such a name may be the remains of a lost one."""
        return ()

    def unread_blocks(self, line, facts):
        """[(disk number, byte offset, length)] of the raw blocks that the file or volume of the view line owns and no read returns: unwritten
        extents, blocks behind the end (exposes.py; a design's "stale" says that they hold old data). facts: the tally's object of the same
        number or path, or {}. Override for a file on another disk than the image, or where the view has no FIEMAP."""
        return [(0, *x) for x in exposes.fiemap_unread(line, self.fs)]

    def line_case(self, line, cases):
        """The one of the fixture's `cases` that a kernel log line (KERNEL_PROBLEMS) is about, None when the line does not say. For a
        volume the driver may refuse in part (LVM), so that a line about a sound part is not taken for the refused one's."""
        return None

    def view_options(self, mount):
        """The options that open the volume as it lies, from the build's: read-only, log replay off, the other disks still named. They are
        the view's, unless replayed_options gives others."""
        return ["ro"]

    def reader_options(self, mount):
        """The options of the reader run, from the build's: with READER_OPTIONS. A format whose volume opens with a device left out
        (self.missing) only with an option of its own adds it here and in view_options."""
        return list(mount) + [o for o in self.READER_OPTIONS if o not in mount]

    RUN_VALUES = ()   # volume keys of the view of a replayed log that count the run that made it (ext4: the bytes written since the format)

    def without_run_values(self, volume, lines, since, until, built=None):
        """The volume record and the entry lines of the view of a replayed log as written: without what that run alone gave, which no reader
        can reproduce. A recovery stamps the clock of the moment on what it changes, so every time (of an entry, or a volume key
        `*_time` in seconds) between `since` and `until` (seconds since the epoch, the host's before and after the boot) is left
        out, and so are the RUN_VALUES. A time that the image stores, one in the future too, lies outside that run; built: the
        end of the image's build (built_at), no time up to which is left out, however soon after the build the run follows."""
        low = since - CLOCK_SLACK if built is None else max(since - CLOCK_SLACK, built + 1)
        def iso(t):
            return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        a, b = iso(low), iso(until + CLOCK_SLACK)

        def stamped(k, v):
            if k in ("mtime", "atime", "ctime", "btime"):
                return isinstance(v, str) and v[4:5] == "-" and a <= v[:19] <= b
            return k.endswith("_time") and type(v) is int and low <= v <= until + CLOCK_SLACK
        keep = lambda x: {k: v for k, v in x.items() if k not in self.RUN_VALUES and not stamped(k, v)}  # noqa: E731
        return keep(volume), [keep(x) for x in lines]

    @staticmethod
    def built_at(record):
        """When the image's build ended, in seconds since the epoch: the last `ended` of the build record's log, or None."""
        ends = [x["ended"] for x in record.get("log", []) if x.get("ended")]
        return datetime.datetime.fromisoformat(max(ends).replace("Z", "+00:00")).timestamp() if ends else None

    def replayed_options(self, facts, mount):
        """The options of the view of a volume with a log to replay, or None when it has none. facts: the tally's facts of the volume;
        mount: the build's options. The view hook then runs again on a fresh copy opened with exactly these options, which let the driver recover the volume: XFS `ro` where
        view_options says `ro,norecovery`. The other disks are named here too. A format that gives options here is also in
        fixturelib.NO_REPLAY."""
        return None

    def open_commands(self, dev, mnt, mtype, options):
        """What opens the volume. The first one's program is what a boot's log starts with (replay.py tells boots apart by it)."""
        return [["mount", "-t", mtype] + (["-o", ",".join(options)] if options else []) + [dev, mnt]]

    def close_commands(self, dev, mnt):
        return [["umount", mnt]]

    def entry_values(self, vm, path, kind, fd, guard):
        """More scoped values of one entry, {"<fs>:<name>": value}. path: bytes; fd: open for a file or directory, else None;
        guard(operation, call): the call's result, or None with the errno name kept in the entry's `errors`."""
        return {}

    def volume_values(self, vm):
        """More values of the volume, {"<fs>:<name>": value}; `label` and `uuid` too where the driver has no ioctl for them.
        vm.text_raw(bytes) gives a label's text and, when it is not valid UTF-8, the hex for `label_raw`."""
        return {}

    def view(self, vm, seed):
        """(entry lines, volume record) of the open volume; override for a format that is not one mounted tree."""
        return vm.walk(), vm.volume()

    def read_case(self, vm, case):
        """The reader run's read of one case's object, each access said first (vm.step): a reader word (OSError: error-on-access; the engine makes it `hangs` when vm.list_folder met a list that goes round), or (word, [other words that hold]), which
        the observation keeps in the case's `also`. The engine adds `warn-continue` there beside `read-only-only` by itself when the kernel
        log has a problem line, so a plug-in that asks for a read-write open says `read-only-only` whatever the log holds.
        `vm.read_subject(case)` reads all of the case's folder and raises the first OSError at its end. A hook that reads objects of /cases another way
        adds their paths in the view (`/cases/...`) to `vm.READ`: observe names every path of a case's folder that is not there."""
        return vm.read_subject(case)

    # ---- observing (host) ----------------------------------------------------------------------------------------------------
    REGISTRY = {}               # {key: (meaning, kind, encoding, source)} of the view's scoped keys (rules.md section 8); the
    #                             engine describes the keys of its own (observe.REGISTRY)

    IN_VM = ()                  # which of "dump", "check" and "other_readers" run in the build VM under the pinned kernel (LVM: vgck,
    #                             thin_check, a repair of an active group), each in a boot of its own. The hook then gets vmjob as
    #                             `el`, with the same tool, tool_env, run_tool and Fatal, and the disks as /dev/vda, ...; the volume
    #                             is not open: the hook opens it with el.open_volume([], logged=False) when it needs it, and the
    #                             engine closes it. dump and other_readers get a copy of their own, check the copy it may repair

    def dump_commands(self, el, disks, numbers):
        """The dump tools' commands: disks: the names of the disks (in the VM their devices), the image first; numbers: the object numbers of the view."""
        raise NotImplementedError("dump_commands or dump")

    def dump(self, el, img, others, numbers, cmdfile):
        """The raw dump text; a tool that printed nothing at all fails observe, any other exit is written beside its output."""
        import subprocess
        parts = []
        disks = [img] + [p for p, _ in others]
        names = [str(p) if p.parent == Path("/dev") else p.name for p in disks]   # in the VM: the devices
        for argv in self.dump_commands(el, names, numbers):
            r = subprocess.run(el.resolved(argv), cwd=img.parent, env=el.tool_env(), capture_output=True, text=True, errors="surrogateescape")
            if r.returncode != 0 and not (r.stdout + r.stderr).strip():
                raise el.Fatal(f"{argv[0]} exit {r.returncode}")
            text = f"$ {' '.join(argv)}\n" + r.stderr + r.stdout
            parts.append(text + ("" if text.endswith("\n") else "\n") + (f"# exit {r.returncode}\n" if r.returncode else ""))
        return "".join(parts)

    def oracle(self, lines, facts, volume):
        """The second oracle: [{"path", "fact", "view", "dump"}] where the view (its entry lines, its volume record) and the
        image's tally facts differ."""
        raise NotImplementedError("oracle")

    def check(self, el, img, others, volume):
        """The checker's repair run on a copy (rules.md section 3); None: the format has no checker. Else {"runs":
        [el.run_tool(...), ...], "state": "clean" | "fixed" | "report-only" | "abort" (a run has "ended": a signal or the limit, run_to_end), "repaired": the copy may hold a repair}.
        others: [(path, role)] of the copy's other disks; volume: the image's volume facts."""
        return None

    def case_state(self, case, checked):
        """The checker's state for one case, from what `check` returned (`checked`, with any key of the plug-in's own, such as LVM's
        {"states": {layer: state}}); None: no checker run read what makes the case, so it has no checker word. By default the state
        of the whole run. No case may be worse than `state`, which counts every run, also of a layer no case is in."""
        return checked["state"]

    def plain_volumes(self):
        """Volumes nobody edited, for rule-check.py --make-plain: [(format argv with $IMG, size in bytes), ...], or
        (argv, size, sector size) for a disk whose sectors are not 512 bytes: every revision, block size and kind of volume the format
        tool writes. The rule of a case an edit makes must hold on none of them."""
        return []

    def boot_lines(self, el, img):
        """The view lines of the boot entries that the disc's boot catalog holds (fixture.md section 4), in catalog order, read from
        the image on the host. The engine writes them after the view's first line; `view` returns entries alone. None by default."""
        return []

    def disc_fields(self, el, img, options):
        """The manifest's `tree`, `trees` and `session_start` (fixture.md section 3) of the view read with these mount options, for
        an image that holds more than its view shows. None by default."""
        return {}

    def other_readers(self, el, img, others):
        """Readers that are not graded, run on a copy, their results kept in the observation: [argv, ...]."""
        return []

    # ---- readers.tsv (readers-table.py) ---------------------------------------------------------------------------------------
    READERS = {}   # {program: {"reader": its package's name in env.tsv, "version", "origin", "role"}}, what readers-table.py's defaults do not say
    IDLE_LINES = re.compile(r"^\s*(Pass|Phase) \d|^\s*- |^\S+ \d[\w.]* \(")   # lines of a checker that say no finding

    def reader_result(self, case, run):
        """The reader word (record-format section 7) of one run of other_readers for a case, or None when it says nothing about it. By default
        its end: a program that ended itself with 0 read everything."""
        ended = run.get("ended") or ""
        return "hangs" if ended.startswith("no end") else "crashes" if ended else "error-on-access" if run["exit"] else "reads-as-valid"


TOOL_LIMIT = 600            # seconds for one run of a checker, a dump tool or another reader (a design's "tool_limit")
TOOL_OUTPUT = 64 << 20      # bytes: a run that writes more does not end either


def view_rows(fmt, el, img, head, entries):
    """The lines of a view file in their order: the volume or disk record, the disc's boot entries, the entries."""
    return [head, *fmt.boot_lines(el, img), *entries]


def lines(text):
    """The lines of a program's output, as a text file has them: a name in it may hold U+0085, U+2028 or a form feed, at which str.splitlines cuts too."""
    out = re.split(r"\r\n|\r|\n", text)
    return out if out[-1] else out[:-1]


def resident(pid):
    """The resident memory in KiB of a running process and all below it, or None where /proc does not say. Of one process its peak so far
    counts, of several what they have now."""
    now, peak, todo = 0, 0, [pid]
    while todo:
        p = todo.pop()
        try:
            said = dict(re.findall(r"^(VmHWM|VmRSS):\s*(\d+)", Path(f"/proc/{p}/status").read_text(), re.M))
            for t in Path(f"/proc/{p}/task").iterdir():
                todo += [int(c) for c in (t / "children").read_text().split()]
        except OSError:   # it ended, or this kernel lists no children
            said = said if todo else {}
        now, peak = now + int(said.get("VmRSS", 0)), max(peak, int(said.get("VmHWM", 0)))
    return max(now, peak) or None


def run_to_end(argv, limit, shown=None, **how):
    """Run a tool for at most `limit` seconds, then stop it and all it started: {"argv" (`shown`, else argv), "exit", "output" (lines), "seconds",
    "memory_mb" (the peak of `resident`, looked at while it ran; left out when nobody saw any)}, and "ended" when it did not come to its own
    end: the signal, or the limit (the output is then its start only)."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        start = time.monotonic()
        p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True, **how)
        end, over, memory, pause = start + limit, None, 0, 0.001
        while over is None:
            try:
                memory = max(memory, resident(p.pid) or 0)
                p.wait(pause)
                break
            except subprocess.TimeoutExpired:
                pause = min(2 * pause, 0.1)
                over = f"no end within {limit} s" if time.monotonic() > end else \
                    f"no end: more than {TOOL_OUTPUT >> 20} MiB of output" if os.fstat(out.fileno()).st_size + os.fstat(err.fileno()).st_size > TOOL_OUTPUT else None
        took = time.monotonic() - start
        if over:
            getattr(os, "killpg", os.kill)(p.pid, getattr(signal, "SIGKILL", signal.SIGTERM))
            try:
                p.wait(30)
            except subprocess.TimeoutExpired:   # it hangs in the kernel
                over += ", and it could not be stopped"
        text = ""
        for f in (out, err):
            f.seek(0)
            text += f.read(20_000 if over else -1).decode("utf-8", "replace")
    code = p.returncode if p.returncode is not None else -9
    ended = over or (f"signal {-code}" + (f" ({signal.Signals(-code).name})" if -code in list(signal.Signals) else "") if code < 0 else None)
    return {"argv": [str(a) for a in (shown or argv)], "exit": code, "output": lines(text), "seconds": round(took, 2),
            **({"memory_mb": round(memory / 1024, 1)} if memory else {}), **({"ended": ended} if ended else {})}


def program(argv):
    """The index of the program in `argv`: 0, or after `env NAME=value ...`."""
    n = 0
    if argv[0] == "env":
        n = next((i for i, a in enumerate(argv[1:], 1) if "=" not in a), 0)
    return n


def case_steps(fmt, argv, mtype):
    """A step's argv with every `/cases/<ID>` written with the case's folder name (Format.case_folder)."""
    return [CASE_PATH.sub(lambda m: fmt.case_folder(m.group(0), mtype or fmt.MOUNT_TYPE), str(a)) for a in argv]


def load(fs):
    """The Format of catalog `fs`, from .claude/skills/corpus-<fs>/scripts/phase2.py (CORPUS_PLUGINS: another skills folder, tests
    only)."""
    if not re.fullmatch(r"[a-z0-9]+", fs or ""):
        raise Fatal(f"not a catalog name: {fs!r}")
    path = skills() / f"corpus-{fs}" / "scripts" / "phase2.py"
    if not path.is_file():
        raise Fatal(f"no Phase 2 plug-in for {fs}: {path}")
    for p in (HERE, REPO / "tools" / "corpus" / "common"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    spec = importlib.util.spec_from_file_location(f"corpus_phase2_{fs}", path)
    mod = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fmt = mod.FORMAT
    if fmt.KERNEL_PROBLEMS is None:
        raise Fatal(f"{path}: KERNEL_PROBLEMS is not set: the regex of the driver's warning and error lines in the kernel log")
    if set(fmt.IN_VM) - {"dump", "check", "other_readers"}:
        raise Fatal(f"{path}: IN_VM {fmt.IN_VM}: dump, check, other_readers")
    fmt.fs = fs
    if fmt.DISK_WRITES and fmt.CONTENT_STREAM != 2:
        raise Fatal(f"{path}: DISK_WRITES takes CONTENT_STREAM = 2, else no content is compared")
    if fs == "lvm" and type(fmt).inside is Format.inside:   # LVM2's listing is in the shared tools until its plug-in gives one
        fmt.inside, fmt.INSIDE_IS_ALL = lvm_listing, False
    fmt.ENV_FILE = fmt.ENV_FILE or f"env-{fs}.tsv"
    fmt.MOUNT_TYPE = fmt.MOUNT_TYPE or fs
    if getattr(mod, "subprocess", None) is subprocess:
        mod.subprocess = BYTES_KEPT
    return fmt


def bytes_kept(kw):
    """Popen's keywords with a text run's output decoded as UTF-8 with surrogate escapes, where it names neither encoding nor errors."""
    if (kw.get("text") or kw.get("universal_newlines")) and kw.get("encoding") is None and kw.get("errors") is None:
        return {**kw, "encoding": "utf-8", "errors": "surrogateescape"}
    return kw


class BytesKept:
    """The `subprocess` a plug-in sees (load): a text run of its own decodes its output with surrogate escapes, as Python has a file name,
    so a byte that is not UTF-8 (dumpe2fs printing a label caf e9, EXT4-VAL-SUPER-023) stays that byte and does not stop the build. The
    rest is subprocess itself."""
    def __getattr__(self, name):
        return getattr(subprocess, name)

    def run(self, *args, **kw):
        return subprocess.run(*args, **bytes_kept(kw))

    def check_output(self, *args, **kw):
        return subprocess.check_output(*args, **bytes_kept(kw))

    def Popen(self, *args, **kw):  # noqa: N802
        return subprocess.Popen(*args, **bytes_kept(kw))


BYTES_KEPT = BytesKept()


def lvm_listing(commands, fx):
    import lvm_inside   # not at the top: it needs written.py, which no boot of the VM does
    return lvm_inside.inside(commands, fx)


def fs_of(slug):
    """The catalog of a slug: its first part (fixture.md section 1)."""
    return str(slug).split("-", 1)[0]

#!/usr/bin/env python3
"""The part of ext4's prepare, build and observe that runs inside the build VM (vm/vm-run.sh beside this script), as root, with the image
as /dev/vda and the repository readable at its WSL path. Started by envlib.vm_job; not run by hand.

Usage (inside the VM):
    vmjob.py prepare --opts O                         mount, mkdir /cases, sync, umount (each logged)
    vmjob.py build --opts O --seed S --case ID...     mount, each case's trigger (logged with --case), sync, umount
    vmjob.py view [--opts O] --seed S [--keys F]      mount -o ro,noload; one line per entry and the volume's driver values
    vmjob.py read --opts O --case ID... [--keys F]    mount read-write; stat, read and getxattr each subject (rules.md section 3)
                                                      --keys: right after the mount, add every key of the keys file F
                                                      (<slug>.keys.json) with fsop.add_keys, as fsop.py crypt-dir added them at
                                                      build time, so encrypted objects read with their real names, contents and
                                                      symlink targets
    vmjob.py cycle --opts O --case ID...              mount read-write and unmount (each logged with --case): the driver's
                                                      mount after a host step (a trigger's .post.sh with `# after: mount`)
    vmjob.py steps --opts O --seed S --file F         mount, each step of the step file F (one JSON object per line:
                                                      {"case": [IDs], "argv": [...]}; `$MOUNT`, `$SEED` substituted, a leading
                                                      `$CONTENT` or `$FSOP` is the content generator or fsop.py), each logged
                                                      with its cases and checked against the build brief's allow-list (STEP_TOOLS);
                                                      then sync, umount. A crash step (`$FSOP crash MODE $MOUNT`, last) leaves
                                                      the volume mounted: no sync, no umount, and after the result line the VM is
                                                      powered off (sysrq o, no sync), the disk as a power cut leaves it
    vmjob.py replay --seed S --file F                 run the logged commands of F ({"case", "argv"} per line) in order, the
                                                      placeholders $MOUNT, $REPO and $TOOLS put back, each logged (MNT, SEED,
                                                      CONTENT set): one VM boot of a fixture's log (a logged crash step ends it
                                                      as above)

A case whose object is the volume (a state of the superblock) has a folder /cases/<ID>/ and no `subject`: its read is the mount.

Every command is logged by fixture-log.py into /job/vm.build.json (the VM's partial record, merged by the host), its paths written
with the placeholders $MOUNT (the mount point), $REPO and $TOOLS (fixture.md "Placeholders"). The result is one
line on stdout, `@@CORPUS-RESULT@@ <json>`: {"uname", "dmesg" (the kernel log, all lines), "record", "view", "volume", "words",
"error"}. The driver's values come from lstat, statx (btime, attributes), FS_IOC_GETFLAGS, FS_IOC_GETVERSION, FS_IOC_FSGETXATTR,
FS_IOC_FIEMAP (data and the xattr block), listxattr/getxattr, readlink, SEEK_DATA/SEEK_HOLE, statfs, FS_IOC_GETFSLABEL,
FS_IOC_GETFSUUID, /proc/self/mountinfo and /sys/fs/ext4/<dev>/ (/proc/fs/ext4/<dev>/options and mb_groups exist only while mounted;
corpus-ext4 SKILL.md).
"""
import argparse
import ctypes
import fcntl
import errno
import hashlib
import json
import os
import re
import socket
import stat
import struct
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent          # .claude/skills/corpus-ext4/scripts
REPO = next(p for p in HERE.parents if (p / "tools" / "corpus" / "common").is_dir())
COMMON = REPO / "tools" / "corpus" / "common"
TRIGGERS = REPO / "catalog" / "ext4" / "triggers"   # case data
sys.path.insert(0, str(COMMON))
import content as gen  # noqa: E402
import fsop  # noqa: E402

DEV, MNT, REC = "/dev/vda", "/run/m", "/job/vm.build.json"
DEVNAME = "vda"
TOOLS = str(Path(os.environ.get("CORPUS_ENV", "/opt/corpus/env.tsv")).parent)   # the pinned tools' root: $TOOLS
PLACES = {"MOUNT": MNT, "REPO": str(REPO), "TOOLS": TOOLS}   # what the logger writes as $MOUNT, $REPO, $TOOLS
os.environ.update({f"FIXTURE_LOG_{k}": v for k, v in PLACES.items()})

FS_IOC_GETFLAGS, FS_IOC_GETVERSION, FS_IOC_FSGETXATTR = 0x80086601, 0x80087601, 0x801C581F
FS_IOC_FIEMAP, FS_IOC_GETFSLABEL, FS_IOC_GETFSUUID = 0xC020660B, 0x81009431, 0x80111500
INODE_FLAGS = [  # linux fs/ext4/ext4.h EXT4_*_FL (as FS_IOC_GETFLAGS reports them)
    (0x1, "secrm"), (0x2, "unrm"), (0x4, "compr"), (0x8, "sync"), (0x10, "immutable"), (0x20, "append"), (0x40, "nodump"),
    (0x80, "noatime"), (0x100, "dirty"), (0x200, "comprblk"), (0x400, "nocompr"), (0x800, "encrypt"), (0x1000, "index"),
    (0x2000, "imagic"), (0x4000, "journal_data"), (0x8000, "notail"), (0x10000, "dirsync"), (0x20000, "topdir"),
    (0x40000, "huge_file"), (0x80000, "extents"), (0x100000, "verity"), (0x200000, "ea_inode"), (0x2000000, "dax"),
    (0x10000000, "inline_data"), (0x20000000, "projinherit"), (0x40000000, "casefold"), (0x80000000, "reserved")]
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


def iso(sec, nsec):
    import datetime
    t = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(seconds=sec)
    return f"{t.year:04d}-{t.month:02d}-{t.day:02d}T{t.hour:02d}:{t.minute:02d}:{t.second:02d}.{nsec:09d}Z"


# ---- logging ---------------------------------------------------------------------------------------------------------------------

def run(*argv, case=(), env=None):
    cmd = [sys.executable, str(COMMON / "fixture-log.py"), "--record", REC, "--on", "build-vm", "run"]
    for c in case:
        cmd += ["--case", c]
    r = subprocess.run(cmd + ["--"] + [str(a) for a in argv], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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


# The build brief's allow-list (plan A5): the commands a step may run, so a fixture log can be translated into a writer's calls.
# Besides these, a step may run the content generator ($CONTENT) and fsop.py ($FSOP: fs-verity, fscrypt, open unlinked files, crash),
# and the pinned tune2fs on the mounted volume's device ($TUNE2FS ... $DEV: the online changes tune2fs makes through the kernel).
STEP_TOOLS = ("mkdir", "mv", "rm", "rmdir", "ln", "truncate", "setfattr", "chattr", "setfacl", "touch", "chown", "chmod", "mknod",
              "mkfifo", "fallocate", "sync", "mount", "umount", "sleep",   # sleep: a wait the driver needs (kmmpd notices a read-only remount after its interval)
              "quotacheck", "quotaon", "quotaoff", "setquota")   # the quota package (corpus-ext4-setup setup-wsl-tools.sh): visible quota files


def real_paths(text):
    """A logged argument with the placeholders ($MOUNT, $REPO, $TOOLS followed by / or the end) put back."""
    for k, v in PLACES.items():
        text = re.sub(re.escape("$" + k) + r"(?=[/\\]|$|[^\w])", lambda m, v=v: v, text)
    return text


def pinned_e2fs(tool):
    """The pinned e2fsprogs' `tool` by full path (env.tsv's e2fsprogs row; the root share has /opt/corpus): logged as $TOOLS/..."""
    for line in Path(TOOLS, "env.tsv").read_text().splitlines():
        parts = line.split("\t")
        if parts[0] == "e2fsprogs" and len(parts) >= 3:
            for sub in ("sbin", "bin"):
                p = Path(parts[2], sub, tool)
                if p.exists():
                    return str(p)
    raise ValueError(f"no pinned {tool} (env.tsv e2fsprogs row)")


def step_argv(argv, seed):
    """A step's argv with $MOUNT and $SEED substituted and a leading $CONTENT/$FSOP expanded; ValueError when not allowed."""
    argv = [str(a).replace("$MOUNT", MNT).replace("$MNT", MNT).replace("$SEED", seed).replace("$DEV", DEV) for a in argv]
    if argv and argv[0] in ("$CONTENT", "$FSOP"):
        return [sys.executable, str(COMMON / ("content.py" if argv[0] == "$CONTENT" else "fsop.py"))] + argv[1:]
    if argv and argv[0] == "$TUNE2FS":   # the pinned tune2fs on the mounted volume's device: no other file may be named
        if any(a.startswith("/") and a != DEV for a in argv[1:]) or DEV not in argv[1:]:
            raise ValueError(f"$TUNE2FS names only {DEV} ($DEV): {' '.join(argv)[:120]}")
        return [pinned_e2fs("tune2fs")] + argv[1:]
    if not argv or os.path.basename(argv[0]) not in STEP_TOOLS:
        raise ValueError(f"step not on the allow-list: {' '.join(argv)[:120]}")
    if argv[0] in ("mount", "umount"):
        rest = argv[1:]
        plain = [a for i, a in enumerate(rest) if not a.startswith("-") and not (i and rest[i - 1] in ("-o", "-t"))]
        if any(a not in (DEV, MNT) for a in plain):
            raise ValueError(f"mount or umount of something other than {DEV} at {MNT}: {' '.join(argv)}")
    return argv


def read_steps(path):
    out = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip() and not line.lstrip().startswith("#"):
            s = json.loads(line)
            if not isinstance(s.get("argv"), list):
                raise ValueError(f"{path}:{n}: no argv list")
            out.append(s)
    return out


def mount_argv(opts, ro=False):
    o = [x for x in (["ro", "noload"] if ro else []) + (opts.split(",") if opts else []) if x]
    return ["mount", "-t", "ext4"] + (["-o", ",".join(o)] if o else []) + [DEV, MNT]


# ---- the driver's values ---------------------------------------------------------------------------------------------------------

libc = ctypes.CDLL(None, use_errno=True)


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
FIEMAP_MAX = 65536   # the observer's cap: a block map that loops maps 2^30 blocks, each its own extent (EXT4-INV-BLOCKMAP-003)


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
    out, fd, pos = [], os.open(path, os.O_RDONLY), 0
    try:
        while pos < size:
            try:
                data = os.lseek(fd, pos, os.SEEK_DATA)
            except OSError:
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


def content_of(path, size):
    """{"sha256", "holes"} (fixture.md section 4): the holes by SEEK_DATA/SEEK_HOLE, and the SHA-256 of the bytes of the data
    ranges, in offset order. A hole is never read, so a 16 TiB sparse file hashes as fast as its data; a file without holes hashes
    its whole content."""
    holes = holes_of(path, size)
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for off, ln in data_ranges(holes, size):
            f.seek(off)
            while ln > 0:
                chunk = f.read(min(1 << 20, ln))
                if not chunk:
                    break
                h.update(chunk)
                ln -= len(chunk)
    return {"sha256": h.hexdigest(), "holes": holes}


def errno_name(e):
    return errno.errorcode.get(e.errno, f"E{e.errno}") if e.errno is not None else "EUNKNOWN"


def entry(rel, seed, errors=None):
    """One view line. `errors` ({operation: errno name}, from the walk: `readdir`) collects every call the driver refused
    for this object: the key is the operation (`lstat`, `statx`, `listxattr`, `getxattr:<name>`, `readlink`, `open`, `read`,
    `seek`, `readdir`, the ioctl's name, `FS_IOC_FIEMAP:xattr`), the values that call would give stay null, and the walk goes
    on. ENOKEY is not an error here: an encrypted inode whose key is not loaded fails open and readlink with it (fs/crypto),
    and its target, content and ioctl fields are null, the rest (statx, xattr names) what the driver shows without the key."""
    errors = dict(errors or {})

    def guard(op, fn):
        try:
            return fn()
        except OSError as e:
            if e.errno != errno.ENOKEY:
                errors[op] = errno_name(e)
            return None
        except TooManyExtents:   # not the driver's refusal: the observer stops past FIEMAP_MAX extents
            errors[op] = f"OVER_{FIEMAP_MAX}_EXTENTS"
            return None

    p = os.fsencode(MNT) + rel if rel != b"/" else os.fsencode(MNT)
    line = {"path": rel.decode("utf-8", "replace")}
    try:
        os.path.basename(rel).decode("utf-8")
    except UnicodeDecodeError:   # the path cannot show this name exactly: its bytes
        line["name_raw"] = os.path.basename(rel).hex()
    st = guard("lstat", lambda: os.lstat(p))
    t = "other" if st is None else {stat.S_IFREG: "file", stat.S_IFDIR: "dir", stat.S_IFLNK: "symlink", stat.S_IFCHR: "chardev",
                                    stat.S_IFBLK: "blockdev", stat.S_IFIFO: "fifo", stat.S_IFSOCK: "socket"}.get(
                                        stat.S_IFMT(st.st_mode), "other")
    sx = (guard("statx", lambda: statx(p)) if st is not None else None) or {}
    line.update({"type": t, "size": st and st.st_size,
                 "mode_octal": st and "0%o" % st.st_mode, "owner": st and {"uid": st.st_uid, "gid": st.st_gid},
                 "nlink": st and st.st_nlink, "object": st and st.st_ino,
                 "mtime": st and iso(*divmod(st.st_mtime_ns, 10 ** 9)), "atime": st and iso(*divmod(st.st_atime_ns, 10 ** 9)),
                 "ctime": st and iso(*divmod(st.st_ctime_ns, 10 ** 9)), "btime": sx.get("btime")})
    xa = {}
    for n in sorted((guard("listxattr", lambda: os.listxattr(p, follow_symlinks=False)) if st is not None else None) or []):
        v = guard(f"getxattr:{n}", lambda: os.getxattr(p, n, follow_symlinks=False))
        xa[n] = None if v is None else {"bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
    line["xattrs"] = xa or None
    line["target"] = guard("readlink", lambda: os.readlink(p).decode("utf-8", "replace")) if t == "symlink" else None
    line["content"] = None
    if t == "file":
        holes = guard("seek", lambda: holes_of(p, st.st_size))
        if holes is not None:
            line["content"] = guard("read", lambda: content_of(p, st.st_size))
    line["category"] = "driver-created" if rel in (b"/", b"/lost+found") else "ordinary"
    sc = {"ext4:statx_attributes": sx.get("attributes"), "ext4:blocks": sx.get("blocks"), "ext4:blksize": sx.get("blksize"),
          "ext4:rdev": sx.get("rdev") if t in ("chardev", "blockdev") else None,
          "ext4:flags": None, "ext4:generation": None, "ext4:xflags": None, "ext4:projid": None, "ext4:fsx_extsize": None,
          "ext4:fsx_nextents": None, "ext4:fsx_cowextsize": None, "ext4:fiemap": None, "ext4:fiemap_xattr": None}
    fd = guard("open", lambda: os.open(p, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)) if t in ("file", "dir") else None
    if fd is not None:  # an ioctl on a device node or fifo would reach the device, and a symlink cannot be opened
        try:
            fl = guard("FS_IOC_GETFLAGS", lambda: ioctl_u(fd, FS_IOC_GETFLAGS, 8, "<Q")[0])
            sc["ext4:flags"] = None if fl is None else names(fl & 0xFFFFFFFF, INODE_FLAGS)
            gen_ = guard("FS_IOC_GETVERSION", lambda: ioctl_u(fd, FS_IOC_GETVERSION, 8, "<Q")[0])
            sc["ext4:generation"] = None if gen_ is None else gen_ & 0xFFFFFFFF
            fsx = guard("FS_IOC_FSGETXATTR", lambda: ioctl_u(fd, FS_IOC_FSGETXATTR, 28, "<IIIII8x"))
            if fsx is not None:
                xf, ext, nex, proj, cow = fsx
                sc.update({"ext4:xflags": names(xf, XFLAGS), "ext4:projid": proj, "ext4:fsx_extsize": ext,
                           "ext4:fsx_nextents": nex, "ext4:fsx_cowextsize": cow})
            sc["ext4:fiemap"] = guard("FS_IOC_FIEMAP", lambda: fiemap(fd))
            sc["ext4:fiemap_xattr"] = guard("FS_IOC_FIEMAP:xattr", lambda: fiemap(fd, xattr=True))
        finally:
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


def walk(seed):
    """Every entry's view line; a directory the driver refuses to list gets `readdir` in its errors, and the walk goes on."""
    base = os.fsencode(MNT)
    rels, refused = [b"/"], {}

    def onerror(e):
        if e.filename is not None and e.errno != errno.ENOKEY:
            refused[os.fsencode(e.filename)[len(base):] or b"/"] = errno_name(e)

    for dirpath, dirnames, filenames in os.walk(base, onerror=onerror):
        rel = dirpath[len(base):] or b"/"
        rels += [rel.rstrip(b"/") + b"/" + n for n in dirnames + filenames]
    return [entry(r, seed, {"readdir": refused[r]} if r in refused else None) for r in rels]


def read_text(p):
    try:
        return Path(p).read_text().strip()
    except OSError:
        return None


def volume():
    s = os.statvfs(MNT)
    fd = os.open(MNT, os.O_RDONLY)
    try:
        label = fcntl.ioctl(fd, FS_IOC_GETFSLABEL, bytes(256)).split(b"\0")[0].decode("utf-8", "replace")
        u = fcntl.ioctl(fd, FS_IOC_GETFSUUID, bytes(17))
        raw = u[1:1 + u[0]].hex()
        uuid = f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}" if len(raw) == 32 else raw
    finally:
        os.close(fd)
    v = {"label": label or None, "uuid": uuid,
         "ext4:statfs_bsize": s.f_bsize, "ext4:statfs_frsize": s.f_frsize, "ext4:statfs_blocks": s.f_blocks,
         "ext4:statfs_bfree": s.f_bfree, "ext4:statfs_bavail": s.f_bavail, "ext4:statfs_files": s.f_files,
         "ext4:statfs_ffree": s.f_ffree, "ext4:statfs_namemax": s.f_namemax, "ext4:statfs_flags": names(s.f_flag, ST_FLAGS)}
    opts = None
    try:  # bytes: a text read of procfs came back empty in the VM (twice, 2026-12-12), so read raw and say why on failure
        with open("/proc/self/mountinfo", "rb") as f:
            info = f.read().decode("utf-8", "replace")
    except OSError as e:
        info = f"({type(e).__name__}: {e})"
    for line in info.splitlines():
        left, _, right = line.partition(" - ")
        if left.split()[4:5] == [MNT]:
            opts = right.split()[2].split(",")  # the superblock options the driver reports for this mount
    if opts is None:  # once seen as a silent null in the second fixture and not reproduced: fail loudly instead
        raise RuntimeError(f"the view mount {MNT} is not in /proc/self/mountinfo: {info[-500:]!r}")
    v["ext4:mount_options"] = opts
    sysd = Path(f"/sys/fs/ext4/{DEVNAME}")  # the files that mirror superblock fields (not the tunables or runtime counters)
    for n in ("errors_count", "first_error_time", "first_error_ino", "first_error_block", "first_error_func", "first_error_line",
              "first_error_errcode", "last_error_time", "last_error_ino", "last_error_block", "last_error_func", "last_error_line",
              "last_error_errcode", "lifetime_write_kbytes"):
        val = read_text(sysd / n)
        key = "ext4:sysfs_" + n
        if n.endswith("_func"):
            v[key] = val or None
        else:
            v[key] = int(val) if val not in (None, "") and val.lstrip("-").isdigit() else None
    return v


# ---- commands --------------------------------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "build", "view", "read", "cycle", "steps", "replay"])
    ap.add_argument("--opts", default="")
    ap.add_argument("--seed", default="")
    ap.add_argument("--case", action="append", default=[])
    ap.add_argument("--file")
    ap.add_argument("--keys", help="a keys file whose keys are added right after the mount (view, read)")
    a = ap.parse_args()
    try:
        socket.sethostname("corpus-vm")
    except OSError:
        pass
    res = {"uname": os.uname().release, "record": None, "view": None, "volume": None, "words": None, "error": None}
    try:
        if a.cmd == "prepare":
            run(*mount_argv(a.opts))
            run("mkdir", f"{MNT}/cases")
            run("sync", "-f", MNT)
            run("umount", MNT)
        elif a.cmd == "build":
            run(*mount_argv(a.opts))
            env = dict(os.environ, MNT=MNT, SEED=a.seed, CONTENT=f"{sys.executable} {COMMON / 'content.py'}")
            for c in a.case:
                run("bash", TRIGGERS / f"{c}.sh", case=[c], env=env)
            run("sync", "-f", MNT)
            run("umount", MNT)
        elif a.cmd == "steps":
            steps = read_steps(a.file)
            argvs = [step_argv(s["argv"], a.seed) for s in steps]   # every step checked before the first runs
            run(*mount_argv(a.opts))
            env = dict(os.environ, MNT=MNT, SEED=a.seed, CONTENT=f"{sys.executable} {COMMON / 'content.py'}")
            for s, argv in zip(steps, argvs):
                run(*argv, case=s.get("case") or [], env=env)
            if os.path.ismount(MNT) and not crashed():   # a crash step leaves the volume mounted: the boot ends below
                if not os.statvfs(MNT).f_flag & os.ST_RDONLY:   # a volume the driver remounted read-only (errors=remount-ro
                    run("sync", "-f", MNT)                       # after an ext4_error, a journal abort): no sync, EROFS
                run("umount", MNT)
        elif a.cmd == "replay":
            env = dict(os.environ, MNT=MNT, SEED=a.seed, CONTENT=f"{sys.executable} {COMMON / 'content.py'}")
            for s in read_steps(a.file):
                run(*[real_paths(str(x)) for x in s["argv"]], case=s.get("case") or [], env=env)
            if os.path.ismount(MNT) and not crashed():
                run("umount", MNT)
        elif a.cmd == "cycle":
            run(*mount_argv(a.opts), case=a.case)
            run("umount", MNT, case=a.case)
        elif a.cmd == "view":
            subprocess.run(mount_argv(a.opts, ro=True), check=True, capture_output=True)
            try:
                if a.keys:
                    res["keys_added"] = fsop.add_keys(MNT, a.keys)
                res["view"], res["volume"] = walk(a.seed), volume()
            finally:
                subprocess.run(["umount", MNT], capture_output=True)
        elif a.cmd == "read":
            words = {}
            if subprocess.run(mount_argv(a.opts), capture_output=True).returncode != 0:
                words = {c: "refuses" for c in a.case}
            else:
                try:
                    if a.keys:
                        res["keys_added"] = fsop.add_keys(MNT, a.keys)
                    for c in a.case:
                        p = f"{MNT}/cases/{c}/subject"
                        if not os.path.lexists(p) and os.path.isdir(f"{MNT}/cases/{c}"):
                            words[c] = "reads-as-valid"  # the volume is the object: the mount was the read
                            continue
                        try:
                            st = os.lstat(p)
                            if stat.S_ISREG(st.st_mode):   # its data ranges: a hole is never read (a 16 TiB sparse file)
                                content_of(p, st.st_size)
                            elif stat.S_ISLNK(st.st_mode):
                                os.readlink(p)
                            elif stat.S_ISDIR(st.st_mode):
                                os.listdir(p)
                            for n in os.listxattr(p, follow_symlinks=False):
                                os.getxattr(p, n, follow_symlinks=False)
                            words[c] = "reads-as-valid"
                        except OSError:
                            words[c] = "error-on-access"
                    ro = bool(os.statvfs(MNT).f_flag & 1)
                    if ro:  # came up read-only, or went read-only on access
                        words = {c: ("goes-read-only" if w == "reads-as-valid" else w) for c, w in words.items()}
                finally:
                    subprocess.run(["umount", MNT], capture_output=True)
            res["words"] = words
    except Exception as e:  # reported to the host in the result line
        res["error"] = f"{type(e).__name__}: {e}"
    res["dmesg"] = subprocess.run(["dmesg"], capture_output=True, text=True).stdout.splitlines()
    if os.path.exists(REC):
        res["record"] = json.loads(Path(REC).read_text())
    print("@@CORPUS-RESULT@@ " + json.dumps(res, ensure_ascii=False))
    if crashed() and a.cmd in ("steps", "replay"):
        run_crash_then()   # crash gdb: the operation the host's debugger cuts (the VM is killed inside it)
        power_off()   # the end of a crash step: no sync, no umount
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""File operations of a Btrfs fixture build that no allow-listed program does (`$OPS` in a step), each one call or a few with explicit parameters:

    ops.py fsync PATH...                              fsync of each, a folder too, in this order: what it writes goes to the log
    ops.py append TIMES SIZE FILE... --root MOUNT --seed S    SIZE bytes to each file in turn, TIMES times, each synced: extents out of a row
    ops.py zeros FILE OFF:LEN[,...]                   zeros written there, no holes
    ops.py clone FROM TO FROM_OFF TO_OFF LEN          FICLONERANGE; TO is made when it is not there; LEN 0: up to the end
    ops.py names DIR HEX...                           empty files in DIR whose names are the bytes HEX
    ops.py symlink LINK HEX                           a link whose target is the bytes HEX
    ops.py setxattr PATH NAME_HEX VALUE_HEX           lsetxattr; `-` for no bytes
    ops.py encoded FILE SIZE DATA LEVEL --root MOUNT --seed S  BTRFS_IOC_ENCODED_WRITE: DATA bytes of the generator and zeros up to SIZE, as one zlib stream of LEVEL
    ops.py label MOUNT TEXT                           FS_IOC_SETFSLABEL
    ops.py clone-disk FROM TO                         every byte of one disk onto another of its size or more, unmounted: a cloned or a set aside member
    ops.py swap-disks A B                             every byte of two unmounted disks of one size, each onto the other: the engine mounts disk 0 only
    ops.py throttle DEVID BYTES                       the speed limit of scrub and replace on that device of the one mounted volume, bytes per second (sysfs)
    ops.py relocate MOUNT                             start a balance of the metadata that gets the CPU only when nothing else wants it, come back when it has relocation trees, and keep the CPU busy from then on
    ops.py resend SUBVOLUME FOLDER                    btrfs send of a read-only subvolume, received in that folder
Python 3.9+, standard library only; also in the build VM."""
import ctypes
import os
import struct
import sys
import zlib
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
FICLONERANGE, FS_IOC_SETFSLABEL = 0x4020940D, 0x41009432       # linux:include/uapi/linux/fs.h
BTRFS_IOC_ENCODED_WRITE = 0x40809440                           # linux:include/uapi/linux/btrfs.h: _IOW(0x94, 64, struct btrfs_ioctl_encoded_io_args), 128 bytes


def option(a, name, default=None):
    if name in a:
        n = a.index(name)
        val = a[n + 1]
        del a[n:n + 2]
        return val
    return default


raw = lambda h: b"" if h == "-" else bytes.fromhex(h)  # noqa: E731


def main():
    import fcntl
    a = sys.argv[1:]
    seed, stream, root = option(a, "--seed"), int(option(a, "--stream", "2")), option(a, "--root")
    cmd, a = a[0], a[1:]
    if cmd == "fsync":
        for p in a:
            fd = os.open(p, os.O_RDONLY)
            os.fsync(fd)
            os.close(fd)
    elif cmd == "append":
        import content
        times, size = int(a[0]), int(a[1])
        for k in range(times):
            for f in a[2:]:
                fd = os.open(f, os.O_CREAT | os.O_WRONLY, 0o644)
                os.pwrite(fd, content.stream(seed, "/" + os.path.relpath(f, root), k * size, size, stream), k * size)
                os.fsync(fd)
                os.close(fd)
    elif cmd == "zeros":
        fd = os.open(a[0], os.O_CREAT | os.O_WRONLY, 0o644)
        for r in a[1].split(","):
            off, n = map(int, r.split(":"))
            os.pwrite(fd, bytes(n), off)
        os.close(fd)
    elif cmd == "clone":
        s, d = os.open(a[0], os.O_RDONLY), os.open(a[1], os.O_CREAT | os.O_WRONLY, 0o644)
        fcntl.ioctl(d, FICLONERANGE, struct.pack("<qQQQ", s, int(a[2]), int(a[4]), int(a[3])))
    elif cmd == "names":
        for h in a[1:]:
            os.close(os.open(os.fsencode(a[0]) + b"/" + bytes.fromhex(h), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
    elif cmd == "symlink":
        os.symlink(bytes.fromhex(a[1]), os.fsencode(a[0]))
    elif cmd == "setxattr":
        os.setxattr(os.fsencode(a[0]), raw(a[1]), raw(a[2]), follow_symlinks=False)
    elif cmd == "encoded":
        import content
        size, n = int(a[1]), int(a[2])
        z = zlib.compress(content.stream(seed, "/" + os.path.relpath(a[0], root), 0, n, stream) + bytes(size - n), int(a[3]))
        if not size - 4096 < len(z) < size:
            print(f"the stream has {len(z)} bytes, which saves a sector or nothing", file=sys.stderr)
            return 1
        fd = os.open(a[0], os.O_CREAT | os.O_RDWR, 0o644)
        buf = ctypes.create_string_buffer(z, len(z))
        iov = ctypes.create_string_buffer(struct.pack("<QQ", ctypes.addressof(buf), len(z)))
        # iov, iovcnt, offset, flags, len, unencoded_len, unencoded_offset, compression (1: zlib), encryption, reserved
        fcntl.ioctl(fd, BTRFS_IOC_ENCODED_WRITE, struct.pack("<QQqQQQQII64x", ctypes.addressof(iov), 1, 0, 0, size, size, 0, 1, 0))
        os.close(fd)
    elif cmd == "label":
        fd = os.open(a[0], os.O_RDONLY)
        fcntl.ioctl(fd, FS_IOC_SETFSLABEL, os.fsencode(a[1]).ljust(256, b"\0"))
        os.close(fd)
    elif cmd in ("clone-disk", "swap-disks"):
        x, y = (os.open(p, os.O_RDWR) for p in a)
        at = 0
        while b := os.pread(x, 1 << 20, at):
            c = os.pread(y, len(b), at)
            if b != c:                                         # what is equal is not written: the disk's file keeps its holes
                os.pwrite(y, b, at)
                if cmd == "swap-disks":
                    os.pwrite(x, c, at)
            at += len(b)
        for d in (x, y):
            os.fsync(d)
            os.close(d)
    elif cmd == "throttle":
        import glob
        p, = glob.glob(f"/sys/fs/btrfs/*-*/devinfo/{int(a[0])}/scrub_speed_max")
        with open(p, "w") as f:
            f.write(a[1])
    elif cmd == "relocate":
        import subprocess
        import time
        subprocess.Popen(["btrfs", "balance", "start", "-m", a[0]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                         preexec_fn=lambda: os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0)))
        fd, reloc = os.open(a[0], os.O_RDONLY), (1 << 64) - 8
        ready, tell = os.pipe()
        if os.fork():
            os.close(tell)
            if os.read(ready, 1):
                return 0
            print("no relocation tree was seen", file=sys.stderr)
            return 1
        os.setsid()
        for n in (0, 1, 2):
            os.dup2(os.open(os.devnull, os.O_RDWR), n)
        for _ in range(20000):
            key = bytearray(struct.pack("<7Q4I4Q", 1, reloc, reloc, 0, (1 << 64) - 1, 0, (1 << 64) - 1, 132, 132, 8, 0, 0, 0, 0, 0) + bytes(3992))
            fcntl.ioctl(fd, 0xD0009411, key)                   # BTRFS_IOC_TREE_SEARCH: root items of relocation trees
            if struct.unpack_from("<I", key, 64)[0]:
                os.write(tell, b"x")
                end = time.time() + 120                        # the one CPU has work until the crash: the balance stands nearly still
                while time.time() < end:
                    pass
                break
            time.sleep(0.002)
        os._exit(0)
    elif cmd == "resend":
        import subprocess
        out = subprocess.Popen(["btrfs", "send", a[0]], stdout=subprocess.PIPE)
        done = subprocess.run(["btrfs", "receive", a[1]], stdin=out.stdout).returncode
        out.stdout.close()
        return out.wait() or done
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

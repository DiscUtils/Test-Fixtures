#!/usr/bin/env python3
"""File operations of an exFAT fixture build that no allow-listed program does (`$OPS` in a step), each one call with explicit parameters:

    ops.py attr PATH VALUE            FAT_IOCTL_SET_ATTRIBUTES: 0x01 read-only, 0x02 hidden, 0x04 system, 0x20 archive
    ops.py label MOUNT TEXT           FS_IOC_SETFSLABEL
    ops.py create DIR HEX...          empty files in DIR whose names are the bytes HEX
    ops.py names DIR FIRST LAST PAT   empty files PAT % n for n from FIRST to LAST, in order: a folder filled to a known entry
    ops.py unnames DIR FIRST LAST PAT the same files removed
    ops.py append TIMES SIZE FILE... --root MOUNT --seed S    SIZE bytes to each file in turn, TIMES times, each synced: chains in pieces. The bytes are the
                                      content generator's (--seed S, --stream 2; the identity is the file's path below the mount point's)
Python 3.9+, standard library only; also in the build VM."""
import os
import struct
import sys
from pathlib import Path

FAT_IOCTL_SET_ATTRIBUTES, FS_IOC_SETFSLABEL = 0x40047211, 0x41009432   # linux:include/uapi/linux/msdos_fs.h and fs.h


def option(a, name, default=None):
    if name in a:
        n = a.index(name)
        val = a[n + 1]
        del a[n:n + 2]
        return val
    return default


def main():
    a = sys.argv[1:]
    seed, stream, root = option(a, "--seed"), int(option(a, "--stream", "2")), option(a, "--root")
    cmd, a = a[0], a[1:]
    if cmd in ("attr", "label"):
        import fcntl
        fd = os.open(a[0], os.O_RDONLY)
        if cmd == "attr":
            fcntl.ioctl(fd, FAT_IOCTL_SET_ATTRIBUTES, struct.pack("<I", int(a[1], 0)))
        else:
            fcntl.ioctl(fd, FS_IOC_SETFSLABEL, os.fsencode(a[1]).ljust(256, b"\0"))
        os.close(fd)
    elif cmd == "create":
        for h in a[1:]:
            os.close(os.open(os.fsencode(a[0]) + b"/" + bytes.fromhex(h), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
    elif cmd in ("names", "unnames"):
        for n in range(int(a[1]), int(a[2]) + 1):
            p = os.path.join(a[0], a[3] % n)
            os.unlink(p) if cmd == "unnames" else os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
    elif cmd == "append":
        sys.path.append(str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
        import content
        times, size, files = int(a[0]), int(a[1]), a[2:]
        for k in range(times):
            for f in files:
                fd = os.open(f, os.O_CREAT | os.O_WRONLY, 0o644)
                os.pwrite(fd, content.stream(seed, "/" + os.path.relpath(f, root), k * size, size, stream), k * size)
                os.fsync(fd)
                os.close(fd)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

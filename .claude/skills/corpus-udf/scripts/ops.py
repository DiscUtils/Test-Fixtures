#!/usr/bin/env python3
"""UDF's own steps of a fixture build (`$OPS` in a design), run in the build VM on the mounted volume.

Usage: ops.py socket PATH          an AF_UNIX socket bound at PATH: a socket inode, which no allow-listed tool makes
       ops.py truncate-write FILE SIZE OFFSET HEX   open FILE, write the bytes at OFFSET, set SIZE, close: in one open, so the
                                   driver has not yet cut the preallocation off. HEX may be HEX*COUNT
       ops.py mmap-write FILE SIZE OFFSET HEX   the same, FILE set to SIZE first and the bytes written through a shared mapping
"""
import mmap
import os
import socket
import sys


def main(argv):
    if len(argv) == 2 and argv[0] == "socket":
        os.chdir(os.path.dirname(argv[1]))                     # sun_path holds 108 bytes
        s = socket.socket(socket.AF_UNIX)
        s.bind(os.path.basename(argv[1]))
        s.close()
    elif len(argv) == 5 and argv[0] in ("truncate-write", "mmap-write"):
        size, at = int(argv[2], 0), int(argv[3], 0)
        text, _, times = argv[4].partition("*")
        data = bytes.fromhex(text) * int(times or 1)
        fd = os.open(argv[1], os.O_RDWR | os.O_CREAT, 0o644)
        if argv[0] == "mmap-write":
            os.ftruncate(fd, size)
            with mmap.mmap(fd, size) as m:
                m[at:at + len(data)] = data
        else:
            os.pwrite(fd, data, at)
            os.ftruncate(fd, size)
        os.close(fd)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""In the build VM: have the kernel read the partition table of a disk again. Exit 1 when it finds none.

Usage: openpart.py DISK
The kernel writes ` vda: ...` for a table it knows, also for an empty one, and nothing or `unable to read partition table` otherwise
(linux:block/partitions/core.c). Prints its lines about this disk. Python 3.9+, standard library."""
import fcntl
import os
import re
import subprocess
import sys
from pathlib import Path

BLKRRPART = 0x125F


def log():
    return subprocess.run(["dmesg"], capture_output=True, text=True, errors="replace").stdout.splitlines()


def main():
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    before, name = len(log()), os.path.basename(sys.argv[1])
    fd = os.open(sys.argv[1], os.O_RDONLY)
    try:
        fcntl.ioctl(fd, BLKRRPART)
    finally:
        os.close(fd)
    lines = log()[before:]
    table = [x for x in lines if re.search(rf"(?:\] |^) {name}:", x) and "unable to read partition table" not in x]
    parts = [p.name for p in Path(f"/sys/block/{name}").glob(f"{name}*")]     # its line of hundreds of partitions is cut, has no end and is not shown
    print("\n".join(x for x in lines if name in x or "GPT" in x) or (f"{len(parts)} partitions on {name}" if parts else f"no partition table on {name}"))
    return 0 if table or parts else 1


if __name__ == "__main__":
    sys.exit(main())

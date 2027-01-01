#!/usr/bin/env python3
"""Run one command with an image file attached to a loop device, the device's path in place of `@LOOP@` in its arguments, and the
device detached again (also when the command fails). A build step for what e2fsprogs does only on a block device: `mke2fs -J
device=@LOOP@` and `tune2fs -J device=@LOOP@` (ext2fs_add_journal_device refuses a regular file, EXT2_ET_JOURNAL_NOT_BLOCK). The
loop device's number is whatever is free, so it is not in the logged command; the file is. The st_rdev of the loop device lands in
s_journal_dev (the driver rewrites it with the journal_path= mount option).

Usage (Linux, as root):
    loopdev.py [--sector-size N] FILE -- COMMAND [ARG...]
N: the loop device's sector size, 512 (the default) or 4096.

Prints the command's output. Exits with the command's exit code; 2 when the file cannot be attached. Python 3.9+, standard library
only.
"""
import subprocess
import sys

TOKEN = "@LOOP@"


def main(argv):
    sector = []
    if argv[:1] == ["--sector-size"]:
        sector, argv = argv[:2], argv[2:]
    if len(argv) < 3 or argv[1] != "--":
        print("usage: loopdev.py [--sector-size N] FILE -- COMMAND [ARG...]", file=sys.stderr)
        return 2
    path, cmd = argv[0], argv[2:]
    r = subprocess.run(["losetup", "--find", "--show", *sector, path], capture_output=True, text=True)
    dev = r.stdout.strip()
    if r.returncode != 0 or not dev.startswith("/dev/loop"):
        print(f"loopdev: cannot attach {path}: {(r.stderr or r.stdout).strip()}", file=sys.stderr)
        return 2
    try:
        rc = subprocess.run([a.replace(TOKEN, dev) for a in cmd]).returncode
    finally:
        subprocess.run(["losetup", "--detach", dev], check=False)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

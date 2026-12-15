#!/usr/bin/env python3
"""Run one command on an image mounted read-write by fuse2fs (e2fsprogs' FUSE driver), the mount point's path in place of `@MNT`
in its arguments, then unmount and wait for fuse2fs to finish writing (its op_destroy writes the superblock: state, error record).
A build step for what only fuse2fs writes: its form of the error record (EXT4-STATE-008: the libext2fs error code in the block
field, the source file name in the function field). The mount point is a fresh temporary folder, so it is not in the logged
command; the image is.

Usage (Linux, as root, /dev/fuse and fusermount3 present):
    fusemount.py FUSE2FS IMAGE -- COMMAND [ARG...]

COMMAND is one of TOOLS (a file operation through the mount). fuse2fs runs in the foreground (-f) as a child; the command runs
once the mount is in /proc/self/mounts. Prints the command's output. Exits with the command's exit code; 2 when the image cannot
be mounted, fuse2fs did not end after the unmount, or COMMAND is not allowed. Python 3.9+, standard library only.
"""
import os
import subprocess
import sys
import tempfile
import time

TOKEN = "@MNT"
TOOLS = ("truncate", "touch", "mkdir", "rm", "rmdir", "mv", "ln", "chmod", "chown", "setfattr")


def mounted(mnt):
    with open("/proc/self/mounts") as f:
        return any(line.split()[1] == mnt for line in f if len(line.split()) > 1)


def main(argv):
    if len(argv) < 4 or argv[2] != "--":
        print("usage: fusemount.py FUSE2FS IMAGE -- COMMAND [ARG...]", file=sys.stderr)
        return 2
    fuse2fs, image, cmd = argv[0], argv[1], argv[3:]
    if os.path.basename(cmd[0]) not in TOOLS:
        print(f"fusemount: {cmd[0]} is not one of {', '.join(TOOLS)}", file=sys.stderr)
        return 2
    mnt = tempfile.mkdtemp(prefix="fuse2fs-")
    proc = subprocess.Popen([fuse2fs, "-f", image, mnt], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        deadline = time.monotonic() + 20
        while not mounted(mnt):
            if proc.poll() is not None or time.monotonic() > deadline:
                print(f"fusemount: fuse2fs did not mount {image}: {(proc.stdout.read() if proc.poll() is not None else '')}",
                      file=sys.stderr)
                return 2
            time.sleep(0.05)
        rc = subprocess.run([a.replace(TOKEN, mnt) for a in cmd]).returncode
    finally:
        if mounted(mnt):
            subprocess.run(["fusermount3", "-u", mnt], check=False)
        try:
            out, _ = proc.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            print("fusemount: fuse2fs did not end within 60 s of the unmount", file=sys.stderr)
            return 2
        if out.strip():
            print(out.strip())
        os.rmdir(mnt)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

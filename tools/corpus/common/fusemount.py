#!/usr/bin/env python3
"""Run one command on an image mounted read-write by a FUSE driver, the mount point's path in place of `@MNT` in its arguments,
then unmount and wait for the driver to finish writing (fuse2fs' op_destroy writes the superblock: state, error record; ntfs-3g
flushes its volume). A build step for what only such a driver writes, e.g. fuse2fs' form of the error record (the libext2fs error
code in the block field, the source file name in the function field), or NTFS as ntfs-3g writes it. The mount point is a fresh
temporary folder, so it is not in the logged command; the image is.

Usage (Linux, as root, /dev/fuse present; fusermount3 for fuse2fs):
    fusemount.py FUSE [-o OPTIONS] IMAGE -- COMMAND [ARG...]

FUSE is the driver, taken by its file name: fuse2fs (e2fsprogs) runs with -f, ntfs-3g or lowntfs-3g with the mount option
no_detach, so it stays a child. OPTIONS are passed as its mount options (ntfs-3g: permissions, compression, acl,
streams_interface=windows, special_files=wsl, ...). COMMAND is one of TOOLS (a file operation through the mount), or
`python3 content.py ...` (the content.py beside this script). It runs once the mount is in /proc/self/mounts. Prints the
command's output. Exits with the command's exit code; 2 when the image cannot be mounted, the driver did not end after the
unmount, or COMMAND is not allowed. Python 3.9+, standard library only.
"""
import os
import subprocess
import sys
import tempfile
import time

TOKEN = "@MNT"
TOOLS = ("truncate", "touch", "mkdir", "rm", "rmdir", "mv", "ln", "chmod", "chown", "setfattr", "mknod", "mkfifo")
CONTENT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "content.py")
USAGE = "usage: fusemount.py FUSE [-o OPTIONS] IMAGE -- COMMAND [ARG...]"


def mounted(mnt):
    with open("/proc/self/mounts") as f:
        return any(line.split()[1] == mnt for line in f if len(line.split()) > 1)


def driver_argv(fuse, options, image, mnt):
    """The driver's command that stays in the foreground, or None for a program that is not one of the drivers."""
    name = os.path.basename(fuse)
    if name == "fuse2fs":
        return [fuse, "-f"] + (["-o", options] if options else []) + [image, mnt]
    if name in ("ntfs-3g", "lowntfs-3g"):
        return [fuse, "-o", "no_detach" + ("," + options if options else ""), image, mnt]
    return None


def allowed(cmd):
    name = os.path.basename(cmd[0])
    if name == "python3":
        return len(cmd) > 1 and os.path.realpath(cmd[1]) == CONTENT
    return name in TOOLS


def main(argv):
    options = ""
    if len(argv) > 2 and argv[1] == "-o":
        options, argv = argv[2], argv[:1] + argv[3:]
    if len(argv) < 4 or argv[2] != "--":
        print(USAGE, file=sys.stderr)
        return 2
    fuse, image, cmd = argv[0], argv[1], argv[3:]
    name = os.path.basename(fuse)
    if not allowed(cmd):
        print(f"fusemount: {cmd[0]} is not content.py or one of {', '.join(TOOLS)}", file=sys.stderr)
        return 2
    if driver_argv(fuse, options, image, "") is None:
        print(f"fusemount: {name} is not fuse2fs, ntfs-3g or lowntfs-3g", file=sys.stderr)
        return 2
    mnt = tempfile.mkdtemp(prefix="fusemount-")
    proc = subprocess.Popen(driver_argv(fuse, options, image, mnt), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        deadline = time.monotonic() + 20
        while not mounted(mnt):
            if proc.poll() is not None or time.monotonic() > deadline:
                print(f"fusemount: {name} did not mount {image}: {(proc.stdout.read() if proc.poll() is not None else '')}",
                      file=sys.stderr)
                return 2
            time.sleep(0.05)
        rc = subprocess.run([a.replace(TOKEN, mnt) for a in cmd]).returncode
    finally:
        if mounted(mnt):
            subprocess.run(["fusermount3", "-u", mnt] if name == "fuse2fs" else ["umount", mnt], check=False)
        try:
            out, _ = proc.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            print(f"fusemount: {name} did not end within 60 s of the unmount", file=sys.stderr)
            return 2
        if out.strip():
            print(out.strip())
        os.rmdir(mnt)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

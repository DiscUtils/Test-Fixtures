#!/usr/bin/env python3
"""File operations of a ReiserFS fixture build that no allow-listed program does (`$OPS` in a step). Contents are the generator's (content.py), by --root and --seed; a file's
identity is its path, `path#V` for a version V other than 1.

    files DIR NAME FIRST COUNT SIZE [--step N] [--version V]   files named NAME % number; SIZE: bytes, or LOW-HIGH for other sizes, the same in every build
    folders DIR NAME FIRST COUNT                 folders named NAME % number
    subfolders DIR NAME COUNT KEEP              COUNT folders, of which all but the first KEEP go again
    remove DIR NAME FIRST COUNT [--step N]       these names, files or empty folders
    links DIR NAME FIRST COUNT LOW HIGH          symbolic links with targets of LOW to HIGH bytes, and a file s% of 1 to 1499 bytes behind each
    rawname PATH HEX                             the file gets the name HEX in its folder (bytes that no argument of a design can carry)
    collide DIR CHAR TIMES PAIRS COUNT           files whose names (CHAR TIMES times, then PAIRS pairs, each bl or ca) have one r5 value, and behind each a file other-NNN-xxx
    turns DIR ROUNDS FILES STRIDE                FILES files grow in turns: in round K file I gets 4092 bytes at block K*STRIDE+I, with fsync, and a small file after it
    steps TOP TAG FIRST LAST FILL OLD            for the log: a file TOP/steps/<tag>NNN of FILL bytes, the file TOP/marker-<tag>NNN renamed from OLD, then from its last name (OLD `-`: made),
                                                 and fsync of the file, of TOP/steps and of TOP
    spin TOP ROUNDS                              the same with files TOP/steps/vNNNN that are written again and again, ROUNDS times: the log goes round
    churn DIR TIMES                              a file made and removed: the generation counter of the volume goes up
    sync-churn DIR TIMES                         the same with a sync after each
    symlink LINK HEX                             a link whose target is the bytes HEX
    text FILE WORDS                              a file with these bytes
    numbers FILE N...                            a text file with these numbers, one on a line (the list for mkreiserfs -B)
    socket PATH                                  a bound socket
    setxattr PATH NAME_HEX VALUE_HEX             lsetxattr; `-` for no bytes
    fsync PATH...                                fsync of each, a folder too, in this order: each is a commit
    truncate-under-way FILE SIZE SYNCS           a detached process truncates FILE; back after SYNCS calls of sync
    freeze DISK NAME                             every byte of the disk under a mounted volume as it lies there now (O_DIRECT) into /run/NAME: what a power cut would leave
    let-go MNT                                   the processes that hold a file of the volume open end
    thaw NAME DISK                               the copy back onto the unmounted disk
    edit DISK -- EDIT...                         reiserfsedit.py on an unmounted disk
    save DISK START COUNT BS NAME                COUNT blocks of a disk into /run/NAME
    put NAME FILE                                /run/NAME as a file of the volume
Python 3.9+, standard library only; also in the build VM."""
import mmap
import os
import random
import socket
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parents[3] / "tools" / "corpus" / "common"))

raw = lambda h: b"" if h == "-" else bytes.fromhex(h)  # noqa: E731
OPTIONS = ("--seed", "--stream", "--root", "--step", "--version")


def options(a):
    a, val = list(a), {}
    for o in OPTIONS:
        if o in a:
            n = a.index(o)
            val[o] = a[n + 1]
            del a[n:n + 2]
    return a, val


def target(n, r, lo, hi):
    return "/".join(f"{n:04d}-{j:03d}" for j in range(200))[:r.randrange(lo, hi)]


def plan(a, val):
    """The commands that make files, as a list of simple operations: ("write", path, size, version), ("again", ...) cuts the file first, ("symlink", path, target),
    ("folder", path), ("remove", path), ("rename", old, new), ("fsync", path...). None for another command. phase2.py takes the contents from it."""
    cmd, a = a[0], a[1:]
    step, ver = int(val.get("--step", 1)), val.get("--version", "1")
    if cmd == "files":
        d, name, first, count, size = a
        nums = range(int(first), int(first) + int(count), step)
        if "-" in size:
            lo, hi = map(int, size.split("-"))
            r = random.Random(f"{size} {first} {count} {ver}")
            sizes = {n: r.randint(lo, hi) for n in nums}
        else:
            sizes = {n: int(size) for n in nums}
        return [("write", f"{d}/{name % n}", s, ver) for n, s in sizes.items()]
    if cmd == "subfolders":
        return [("folder", f"{a[0]}/{a[1] % n}") for n in range(int(a[3]))]
    if cmd in ("folders", "remove"):
        d, name, first, count = a
        return [("folder" if cmd == "folders" else "remove", f"{d}/{name % n}") for n in range(int(first), int(first) + int(count), step)]
    if cmd == "links":
        d, name, first, count, lo, hi = a
        r, out = random.Random(7), []
        for n in range(int(first), int(first) + int(count)):
            out += [("symlink", f"{d}/{name % n}", target(n, r, int(lo), int(hi))), ("write", f"{d}/s{n:03d}", r.randrange(1, 1500), "1")]
        return out
    if cmd == "collide":
        d, ch, times, pairs, count = a
        out = []
        for n in range(int(count)):
            name = ch * int(times) + "".join("ca" if n >> i & 1 else "bl" for i in reversed(range(int(pairs))))
            out += [("write", f"{d}/{name}", 20, "1"), ("write", f"{d}/other-{n:03d}-xxx", 20, "1")]
        return out
    if cmd == "rawname":
        return [("rawname", a[0], bytes.fromhex(a[1]))]
    if cmd == "turns":
        d, rounds, files, stride = a[0], *map(int, a[1:])
        out = []
        for k in range(rounds):
            for i in range(files):
                out += [("piece", f"{d}/f{i:02d}", (k * stride + i) * 4096, 4092), ("fsync", f"{d}/f{i:02d}"), ("write", f"{d}/s{i:02d}-{k:02d}", 1 + (k * 173 + i * 71) % 899, "1")]
        return out
    if cmd == "steps":
        top, tag, first, last, fill, old = a
        out = []
        for n in range(int(first), int(last) + 1):
            p, m = f"{top}/steps/{tag}{n:03d}", f"{top}/marker-{tag}{n:03d}"
            out += [("write", p, int(fill), "1"), ("write", m, 7, "1") if old == "-" else ("rename", f"{top}/{old}", m), ("fsync", p, f"{top}/steps", top)]
            old = f"marker-{tag}{n:03d}"
        return out
    if cmd == "spin":
        top, rounds = a[0], int(a[1])
        out = []
        for i in range(1, rounds + 1):
            p, m = f"{top}/steps/v{i % 50:04d}", f"{top}/marker-w{i:04d}"
            out += [("again", p, len(f"v{i} ") * (50 + 97 * (i % 40)), str(i)), ("write", m, 7, "1") if i == 1 else ("rename", f"{top}/marker-w{i - 1:04d}", m), ("fsync", p, f"{top}/steps", top)]
        return out
    return None


def fsync(p):
    fd = os.open(p, os.O_RDONLY)
    os.fsync(fd)
    os.close(fd)


def write(p, data, off=0, cut=False):
    fd = os.open(p, os.O_CREAT | os.O_WRONLY | (os.O_TRUNC if cut else 0), 0o644)
    while data:
        n = os.pwrite(fd, data, off)
        data, off = data[n:], off + n
    os.close(fd)


def copy(src, dst, direct):
    """What is equal is not written, so the disk's file keeps its holes."""
    a, b = os.open(src, os.O_RDONLY | (os.O_DIRECT if direct else 0)), os.open(dst, os.O_RDWR | os.O_CREAT, 0o600)
    size, step = os.lseek(a, 0, 2), 1 << 20
    buf = mmap.mmap(-1, step)
    for at in range(0, size, step):
        n = os.preadv(a, [buf], at)
        x = buf[:n]
        if os.pread(b, n, at).ljust(n, b"\0") != x:
            os.pwrite(b, x, at)
    if direct:
        os.ftruncate(b, size)
    os.fsync(b)
    os.close(a)
    os.close(b)


def main():
    a, val = options(sys.argv[1:])
    seed, stream, root = val.get("--seed"), int(val.get("--stream", 2)), val.get("--root")

    def made(p, off, n, ver="1"):
        import content
        return content.stream(seed, "/" + os.path.relpath(p, root) + ("" if ver == "1" else f"#{ver}"), off, n, stream)
    todo = plan(a, val)
    if todo is not None:
        for op, p, *x in todo:
            if op in ("write", "again"):
                write(p, made(p, 0, x[0], x[1]), 0, op == "again")
            elif op == "piece":
                write(p, made(p, x[0], x[1]), x[0])
            elif op == "symlink":
                os.symlink(x[0], p)
            elif op == "folder":
                os.mkdir(p)
            elif op == "remove":
                os.rmdir(p) if os.path.isdir(p) and not os.path.islink(p) else os.unlink(p)
            elif op == "rename":
                os.rename(p, x[0])
            elif op == "rawname":
                os.rename(p, os.path.join(os.path.dirname(os.fsencode(p)), x[0]))
            elif op == "fsync":
                for q in (p, *x):
                    fsync(q)
        if a[0] == "subfolders":
            d, name, count, keep = a[1:]
            others = [f"{d}/{name % n}" for n in range(int(keep), int(count))]
            for work in (os.mkdir, os.rmdir):
                for p in others:
                    work(p)
        return 0
    cmd, a = a[0], a[1:]
    if cmd == "fsync":
        for p in a:
            fsync(p)
    elif cmd in ("churn", "sync-churn"):
        for _ in range(int(a[1])):
            write(a[0] + "/churn", b"")
            if cmd != "churn":
                os.sync()
            os.unlink(a[0] + "/churn")
            if cmd != "churn":
                os.sync()
    elif cmd == "symlink":
        os.symlink(bytes.fromhex(a[1]), os.fsencode(a[0]))
    elif cmd == "text":
        write(a[0], os.fsencode(a[1]))
    elif cmd == "numbers":
        write(a[0], "".join(n + "\n" for n in a[1:]).encode())
    elif cmd == "socket":
        os.chdir(os.path.dirname(a[0]))                        # a socket's path has 107 bytes at most
        s = socket.socket(socket.AF_UNIX)
        s.bind(os.path.basename(a[0]))
        s.close()
    elif cmd == "setxattr":
        os.setxattr(os.fsencode(a[0]), raw(a[1]), raw(a[2]), follow_symlinks=False)
    elif cmd == "truncate-under-way":
        fd = os.open(a[0], os.O_RDWR)
        if os.fork() == 0:
            os.setsid()
            null = os.open(os.devnull, os.O_RDWR)
            for n in (0, 1, 2):
                os.dup2(null, n)
            os.ftruncate(fd, int(a[1]))
            time.sleep(600)
            os._exit(0)
        for _ in range(int(a[2])):
            os.sync()
    elif cmd == "let-go":
        dev = os.stat(a[0]).st_dev
        for pid in [p for p in os.listdir("/proc") if p.isdigit() and int(p) != os.getpid()]:
            try:
                held = any(os.stat(f"/proc/{pid}/fd/{f}").st_dev == dev for f in os.listdir(f"/proc/{pid}/fd"))
            except OSError:
                continue
            if held:
                os.kill(int(pid), 9)
                while os.path.exists(f"/proc/{pid}/fd") and os.path.exists(f"/proc/{pid}/exe"):
                    time.sleep(0.05)
    elif cmd in ("freeze", "thaw"):
        copy(*((a[0], "/run/" + a[1], True) if cmd == "freeze" else ("/run/" + a[0], a[1], False)))
    elif cmd == "edit":
        return subprocess.run([sys.executable, str(HERE / "reiserfsedit.py"), *a], stdin=subprocess.DEVNULL).returncode
    elif cmd == "save":
        fd = os.open(a[0], os.O_RDONLY)
        bs = int(a[3])
        write("/run/" + a[4], os.pread(fd, int(a[2]) * bs, int(a[1]) * bs))
        os.close(fd)
    elif cmd == "put":
        write(a[1], Path("/run", a[0]).read_bytes())
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

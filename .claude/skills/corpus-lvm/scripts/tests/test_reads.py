#!/usr/bin/env python3
"""What the view says of an LV whose reads fail, all of them or now and then: a file stands in for the device. No VM, no root.
    test_reads.py"""
import errno
import hashlib
import os
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[4] / "tools/corpus/phase2"), str(HERE.parents[4] / "tools/corpus/common")]
import phase2  # noqa: E402

SIZE, bad = 3 << 20, []
DATA = bytes(range(256)) * (SIZE >> 8)
lvm = phase2.Lvm.__new__(phase2.Lvm)
pread = os.pread


def check(ok, what, got=""):
    print("ok  " if ok else "FAIL", what, "" if ok else got)
    bad.extend([] if ok else [what])


def seen(first, later, placing=None):
    """The view's line of a device: `first` and `later` are the ranges [from, to) that fail in its first reading and after it; `placing` is the
    error of the reading that places the content (None: none)."""
    runs = []

    def reads(fd, n, at):
        if at == 0 and n == 1 << 20:
            runs.append(at)
        for a, b in first if len(runs) < 2 else later:
            if at < b and a < at + n:
                raise OSError(errno.EIO, "Input/output error")
        return pread(fd, n, at)

    def placed(*a):
        if placing:
            raise OSError(placing, os.strerror(placing))
        return {"ranges": "R"}
    line = {"path": "/vg/r", "content": None, "errors": None, "lvm:readable": None}
    vm = types.SimpleNamespace(tick=lambda: None)
    os.pread, lvm.placed = reads, placed
    try:
        lvm.content(node, SIZE, line)
        if line["content"]:
            lvm.place(vm, line, node, SIZE)
    finally:
        os.pread = pread
    return line


def says(ranges):
    return {"path": "/vg/r", "content": None, "errors": {"read": "EIO"},
            "lvm:readable": {"ranges": ranges, "sha256": hashlib.sha256(b"".join(DATA[a:a + n] for a, n in ranges)).hexdigest()}}


with tempfile.TemporaryDirectory() as d:
    node = Path(d, "r")
    node.write_bytes(DATA)
    whole, start = [(0, SIZE)], [(0, 65536)]
    got = seen([], [])
    check(got["content"] == {"sha256": hashlib.sha256(DATA).hexdigest(), "holes": [], "ranges": "R"} and not got["errors"], "an LV that reads", got)
    check(seen(whole, whole) == says([]), "no byte can be read", seen(whole, whole))
    check(seen(start, start) == says([[65536, SIZE - 65536]]), "the first 64 KiB cannot be read", seen(start, start))
    check(seen([], whole, errno.EIO) == says([]), "read once, then never again", seen([], whole, errno.EIO))
    check(seen([], start, errno.EIO) == says([[65536, SIZE - 65536]]), "read once, then all but the start", seen([], start, errno.EIO))
    check(seen([], [], errno.EIO) == says([[0, SIZE]]), "one reading of three fails", seen([], [], errno.EIO))
    try:
        got = seen([], [], errno.ENXIO)
        check(False, "another error stops", got)
    except OSError as e:
        check(e.errno == errno.ENXIO, "another error stops", e)
print(f"passed: {len(bad)} failure(s)")
sys.exit(bool(bad))

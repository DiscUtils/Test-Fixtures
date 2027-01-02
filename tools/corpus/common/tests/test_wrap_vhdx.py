#!/usr/bin/env python3
"""Tests of wrap_vhdx.py: the disk read back through its block table, and by qemu-img where it is installed.
Run: python tools/corpus/common/tests/test_wrap_vhdx.py   (exit 1 on a failed expectation; standard library only)"""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wrap_vhdx as w  # noqa: E402

M, failures = w.M, 0


def check(name, cond):
    global failures
    failures += not cond
    print(f"{'ok  ' if cond else 'FAIL'} {name}")


def back(path, size, sector):
    b = Path(path).read_bytes()
    ratio, out = (sector << 23) // M, b""
    for k in range(-(-size // M)):
        e = struct.unpack_from("<Q", b, 3 * M + 8 * (k + k // ratio))[0]
        out += b[e >> 20 << 20:][:M] if e & 7 == 6 else bytes(M)
    return out[:size]


with tempfile.TemporaryDirectory(prefix="corpus-wrap-") as t:
    for sector, bare in ((512, False), (4096, False), (512, True)):
        raw = os.urandom(5000) + bytes(6 * M) + os.urandom(M) + b"end".ljust(4096 * 3 - 5000 % 4096, b"\0")
        Path(t, "v").write_bytes(raw)
        disk = Path(t, f"{sector}{bare}.vhdx")
        check("the volume's hash", w.wrap(Path(t, "v"), disk, sector, bare) == hashlib.sha256(raw).hexdigest())
        size = len(raw) if bare else -(-(M + len(raw)) // M) * M + M
        got = back(disk, size, sector)
        check("the volume is at its place", got[0 if bare else M:][:len(raw)] == raw)
        check("zeros take no room", disk.stat().st_size < 9 * M)
        check("the partition", bare or struct.unpack_from("<II", got, 454) == (M // sector, len(raw) // sector))
        if sector == 512 and shutil.which("qemu-img"):   # it opens no other sector size
            subprocess.run(["qemu-img", "convert", "-f", "vhdx", "-O", "raw", str(disk), str(Path(t, "q"))], check=True)
            check("qemu-img reads the same", Path(t, "q").read_bytes()[:size] == got)
sys.exit(1 if failures else 0)

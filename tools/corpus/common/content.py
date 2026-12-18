#!/usr/bin/env python3
"""The deterministic content generator of the corpus (corpus-build section 3): every byte of a fixture's file content is a function of
a seed, the file's identity and the byte's offset, so a view can say `"seed"` instead of shipping bytes and a reader can regenerate them.

The stream: byte o of (seed, identity) is byte (o mod 32) of SHA-256("corpus-content/1" NUL seed NUL identity NUL decimal(o div 32)).
The identity is the file's path inside the volume as display text (`/cases/EXT4-TIME-002/subject`).

Usage:
    content.py write FILE --seed S --identity ID (--size N | --ranges OFF:LEN[,OFF:LEN...])
        write the generator's bytes into FILE (created if missing, never truncated): the whole of [0, N) with --size, or only the
        given ranges with pwrite, leaving the rest as holes
    content.py check FILE --seed S --identity ID [--holes OFF:LEN,...]
        exit 0 when FILE's bytes equal the generator's outside the holes and are zero inside them, 1 when not

Prints nothing on success; one line on a mismatch or an error. Exit 2 when it could not run. Python 3.9+, standard library only, so
it runs on a build host or in a VM as it is.
"""
import argparse
import hashlib
import os
import sys

TAG = b"corpus-content/1"
CHUNK = 32


def stream(seed, identity, offset, length):
    """The generator's bytes [offset, offset+length) for (seed, identity)."""
    out = bytearray()
    first = offset // CHUNK
    last = (offset + length + CHUNK - 1) // CHUNK
    prefix = TAG + b"\0" + str(seed).encode() + b"\0" + identity.encode("utf-8") + b"\0"
    for k in range(first, last):
        out += hashlib.sha256(prefix + str(k).encode()).digest()
    skip = offset - first * CHUNK
    return bytes(out[skip:skip + length])


def parse_ranges(text):
    out = []
    for part in (text or "").split(","):
        if part.strip():
            off, ln = part.split(":")
            out.append((int(off), int(ln)))
    return out


def write(path, seed, identity, ranges):
    os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o644))
    with open(path, "r+b") as f:  # seek past the end and write: the gap stays a hole where the filesystem has them
        for off, ln in ranges:
            pos = 0
            while pos < ln:
                n = min(1 << 20, ln - pos)
                f.seek(off + pos)
                f.write(stream(seed, identity, off + pos, n))
                pos += n


def check(path, seed, identity, holes):
    """None when the file matches, else the first offset that differs."""
    size = os.path.getsize(path)
    hole_at = sorted(holes)
    with open(path, "rb") as f:
        pos = 0
        while pos < size:
            n = min(1 << 20, size - pos)
            got = f.read(n)
            want = bytearray(stream(seed, identity, pos, n))
            for off, ln in hole_at:
                a, b = max(off, pos), min(off + ln, pos + n)
                if a < b:
                    want[a - pos:b - pos] = bytes(b - a)
            if got != bytes(want):
                i = next(i for i in range(len(got)) if got[i] != want[i]) if len(got) == len(want) else min(len(got), len(want))
                return pos + i
            pos += n
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["write", "check"])
    ap.add_argument("file")
    ap.add_argument("--seed", required=True)
    ap.add_argument("--identity", required=True)
    ap.add_argument("--size", type=int)
    ap.add_argument("--ranges")
    ap.add_argument("--holes")
    a = ap.parse_args()
    try:
        if a.cmd == "write":
            if (a.size is None) == (a.ranges is None):
                print("content: give exactly one of --size and --ranges", file=sys.stderr)
                return 2
            write(a.file, a.seed, a.identity, [(0, a.size)] if a.size is not None else parse_ranges(a.ranges))
            return 0
        bad = check(a.file, a.seed, a.identity, parse_ranges(a.holes))
        if bad is not None:
            print(f"content: {a.file} differs from the generator at offset {bad}")
            return 1
        return 0
    except (OSError, ValueError) as e:
        print(f"content: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

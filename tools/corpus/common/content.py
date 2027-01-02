#!/usr/bin/env python3
"""The deterministic content generator of the corpus (fixture.md section 4): every byte of a fixture's file content is a function of a
seed, the file's identity and the byte's offset in the file, so a view can name the source instead of shipping bytes and a reader can
regenerate them. Two streams:

  1  byte o of (seed, identity) is byte (o mod 32) of SHA-256("corpus-content/1" NUL seed NUL identity NUL decimal(o div 32)). It does
     not compress.
  2  byte o is byte (o mod 64) of line k = o div 64. Line k is 64 bytes of text: k*64 as 16 lowercase hex digits, a space, the first 8 hex
     digits of SHA-256(seed NUL identity NUL decimal(k div 8)), a space and the identity in UTF-8, cut to 63 bytes or padded to 63 with
     spaces, then a line feed. It compresses about 19 times, and a byte that comes from another offset or file does not match.

Offset 0 is the first byte of the file, or of the logical volume as its user sees it. The identity is the file's path inside the volume
as display text (`/cases/EXT4-TIME-002/subject`); a second version of a file has its own (`/vg/lv#2`).

Usage:
    content.py write FILE --seed S --identity ID (--size N | --ranges OFF:LEN[,OFF:LEN...]) [--stream 2]
        write the generator's bytes into FILE (created if missing, never truncated): the whole of [0, N) with --size, or only the
        given ranges with pwrite, leaving the rest as holes. Without --stream: stream 1
    content.py check FILE --seed S --identity ID [--holes OFF:LEN,...] [--stream 2]
        exit 0 when FILE's bytes equal the generator's outside the holes and are zero inside them, 1 when not
    content.py check FILE --view VIEW.jsonl --path PATH
        the same against the `content.ranges` that the view has for PATH: every byte of every range, and that FILE ends where they end

Prints nothing on success; one line on a mismatch or an error. Exit 2 when it could not run. Python 3.9+, standard library only, so
it runs on a build host or in a VM as it is.
"""
import argparse
import hashlib
import json
import os
import re
import sys

TAG = b"corpus-content/1"
CHUNK = 32
LINE, LINES = 64, 8   # stream 2: the bytes of a line, the lines that share a hash
STREAMS = (1, 2)
KINDS = {"content": {"stream", "seed", "identity", "at"}, "zero": set(), "other": {"what", "byte", "sha256"}, "undefined": {"why"}}
STEP = 1 << 20


def stream(seed, identity, offset, length, which=1):
    """The generator's bytes [offset, offset+length) for (seed, identity), of stream `which`."""
    if which not in STREAMS:
        raise ValueError(f"no content stream {which!r}")
    if length <= 0:
        return b""
    size = CHUNK if which == 1 else LINE
    first, last = offset // size, (offset + length + size - 1) // size
    key = str(seed).encode() + b"\0" + identity.encode("utf-8") + b"\0"
    if which == 1:
        out = b"".join(hashlib.sha256(TAG + b"\0" + key + str(k).encode()).digest() for k in range(first, last))
    else:
        out = []
        for block in range(first // LINES, (last - 1) // LINES + 1):
            rest = (" " + hashlib.sha256(key + str(block).encode()).hexdigest()[:8] + " ").encode() + identity.encode("utf-8")
            rest = rest[:LINE - 17].ljust(LINE - 17) + b"\n"
            out += [b"%016x" % (k * LINE) + rest for k in range(max(first, block * LINES), min(last, (block + 1) * LINES))]
        out = b"".join(out)
    skip = offset - first * size
    return out[skip:skip + length]


def parse_ranges(text):
    out = []
    for part in (text or "").split(","):
        if part.strip():
            off, ln = part.split(":")
            out.append((int(off), int(ln)))
    return out


def write(path, seed, identity, ranges, which=1):
    os.close(os.open(path, os.O_WRONLY | (0 if str(path).startswith("/dev/") else os.O_CREAT), 0o644))   # a volume that is not active has no device
    with open(path, "r+b") as f:  # seek past the end and write: the gap stays a hole where the filesystem has them
        for off, ln in ranges:
            pos = 0
            while pos < ln:
                n = min(STEP, ln - pos)
                f.seek(off + pos)
                f.write(stream(seed, identity, off + pos, n, which))
                pos += n


def check(path, seed, identity, holes, which=1):
    """None when the file matches, else the first offset that differs."""
    size = os.path.getsize(path)
    hole_at = sorted(holes)
    with open(path, "rb") as f:
        pos = 0
        while pos < size:
            n = min(STEP, size - pos)
            got = f.read(n)
            want = bytearray(stream(seed, identity, pos, n, which))
            for off, ln in hole_at:
                a, b = max(off, pos), min(off + ln, pos + n)
                if a < b:
                    want[a - pos:b - pos] = bytes(b - a)
            if got != bytes(want):
                return pos + first_difference(got, want)
            pos += n
    return None


# ---- ranges: what every byte of a file is (a view line's `content.ranges`) ---------------------------------------------------------

def range_problem(ranges, size):
    """None when each byte of [0, size) lies in exactly one of the `ranges` and each says what it must, else what is wrong."""
    if not isinstance(ranges, list):
        return "the ranges are not a list"
    end = 0
    for n, r in enumerate(ranges):
        if not isinstance(r, dict) or r.get("kind") not in KINDS or set(r) - {"offset", "length", "kind"} - KINDS[r["kind"]]:
            return f"range {n} is not {{offset, length, kind, ...}} of a known kind: {json.dumps(r)[:120]}"
        off, ln, at = r.get("offset"), r.get("length"), r.get("at", 0)
        if any(type(x) is not int or x < 0 for x in (off, ln, at)) or ln == 0:
            return f"range {n}: offset and at are 0 or more, length is 1 or more"
        if off != end:
            return f"{'a gap' if off > end else 'an overlap'} at {min(off, end)}, before range {n}"
        text = {"content": ("seed", "identity"), "other": ("what",), "undefined": ("why",)}.get(r["kind"], ())
        if any(not isinstance(r.get(k), str) or not r[k].strip() for k in text):
            return f"range {n} ({r['kind']}) has no {' or '.join(text)}"
        if r["kind"] == "content" and r.get("stream", 1) not in STREAMS:
            return f"range {n}: no content stream {r['stream']!r}"
        if r["kind"] == "other" and not (type(r.get("byte")) is int and 0 <= r["byte"] < 256 and "sha256" not in r
                                         or "byte" not in r and re.fullmatch(r"[0-9a-f]{64}", str(r.get("sha256")))):
            return f"range {n} (other) has neither the byte that it repeats nor the sha256 of its bytes"
        end = off + ln
    return None if end == size else f"the last range ends at {end}, and the size is {size}"


def first_difference(got, want):
    return next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))


def pieces(offset, length, holes):
    """[offset, offset+length) cut at the edges of the sorted `holes` and every STEP bytes: (offset, length, whether it is in a hole)."""
    pos, end = offset, offset + length
    for a, b in [(h[0], h[0] + h[1]) for h in holes if h[0] + h[1] > offset and h[0] < end] + [(end, end)]:
        a, b = max(a, pos), min(max(b, pos), end)
        while pos < a:
            n = min(STEP, a - pos)
            yield pos, n, False
            pos += n
        if pos < b:
            yield pos, b - pos, True
            pos = b


def difference(read, size, ranges, holes=()):
    """None when what `read(offset, length)` gives is what the ranges say, else (offset, text) of the first byte that is not. Every
    byte of each range is compared, except the undefined ones, and a read at `size` must give nothing. `holes`: sorted [offset, length] that
    the reader reports as holes; they read as zeros and are not read."""
    bad = range_problem(ranges, size)
    if bad:
        return None, bad
    for r in ranges:
        if r["kind"] == "undefined":
            continue
        h, shift = hashlib.sha256(), r.get("at", r["offset"]) - r["offset"]
        for off, ln, hole in pieces(r["offset"], r["length"], holes):
            if hole and r["kind"] == "zero":
                continue
            for pos in range(off, off + ln, STEP):   # a hole's piece can be long
                n = min(STEP, off + ln - pos)
                got = bytes(n) if hole else read(pos, n)
                if r["kind"] == "other" and "sha256" in r:
                    want = got if len(got) == n else got + b"\0"
                    h.update(got)
                elif r["kind"] == "content":
                    want = stream(r["seed"], r["identity"], pos + shift, n, r.get("stream", 1))
                else:
                    want = bytes([r.get("byte", 0)]) * n
                if got != want:
                    i = first_difference(got, want)
                    named = {"content": "the content of " + str(r.get("identity")), "zero": "zero"}.get(r["kind"], r.get("what"))
                    return pos + i, (f"{got[i:i + 48]!r}" if i < len(got) else "the end") + f" where {named} belongs"
        if r["kind"] == "other" and "sha256" in r and h.hexdigest() != r["sha256"]:
            return r["offset"], f"{r['what']}: its {r['length']} bytes have the SHA-256 {h.hexdigest()}"
    more = read(size, 1)
    return (size, f"a read at the size gives {more!r}") if more else None


def file_difference(path, size, ranges, holes=()):
    """difference() of a file or a block device."""
    with open(path, "rb", buffering=0) as f:
        def read(off, n):
            f.seek(off)
            out = b""
            while len(out) < n:
                b = f.read(n - len(out))
                if not b:
                    break
                out += b
            return out
        return difference(read, size, ranges, holes)


def view_ranges(view, path):
    with open(view, encoding="utf-8") as f:
        for x in map(json.loads, filter(str.strip, f)):
            if x.get("path") == path:
                if not (x.get("content") or {}).get("ranges"):
                    raise ValueError(f"{path} has no content.ranges in {view}")
                return x["size"], x["content"]["ranges"]
    raise ValueError(f"no {path} in {view}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["write", "check"])
    ap.add_argument("file")
    ap.add_argument("--seed")
    ap.add_argument("--identity")
    ap.add_argument("--stream", type=int, choices=STREAMS, default=1)
    ap.add_argument("--size", type=int)
    ap.add_argument("--ranges")
    ap.add_argument("--holes")
    ap.add_argument("--view")
    ap.add_argument("--path")
    a = ap.parse_args()
    try:
        if a.cmd == "check" and a.view and a.path:
            bad = file_difference(a.file, *view_ranges(a.view, a.path))
            if bad:
                print(f"content: {a.file} is not what the view says" + (f" at offset {bad[0]}" if bad[0] is not None else "") + f": {bad[1]}")
            return 1 if bad else 0
        if a.seed is None or a.identity is None:
            print("content: give --seed and --identity" + (", or --view and --path" if a.cmd == "check" else ""), file=sys.stderr)
            return 2
        if a.cmd == "write":
            if (a.size is None) == (a.ranges is None):
                print("content: give exactly one of --size and --ranges", file=sys.stderr)
                return 2
            write(a.file, a.seed, a.identity, [(0, a.size)] if a.size is not None else parse_ranges(a.ranges), a.stream)
            return 0
        bad = check(a.file, a.seed, a.identity, parse_ranges(a.holes), a.stream)
        if bad is not None:
            print(f"content: {a.file} differs from the generator at offset {bad}")
            return 1
        return 0
    except (OSError, ValueError) as e:
        print(f"content: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

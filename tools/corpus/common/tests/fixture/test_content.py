#!/usr/bin/env python3
"""Tests for content.py, the deterministic content generator (fixture.md section 4, `content`): the stream is a function of seed,
identity and offset; `write` leaves holes; `check` verifies outside the holes; and a known answer from the first ext4 fixture
(ext4-4k-pilot, `/cases/EXT4-EXTENTS-004/control`) pins the algorithm, so a change to it cannot pass unnoticed.
Run: python tools/corpus/common/tests/fixture/test_content.py   (stdlib only; exit 1 on a failed expectation)"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
CONTENT = COMMON / "content.py"
sys.path.insert(0, str(COMMON))
import content as gen  # noqa: E402

checks = 0
failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


def run(*args):
    p = subprocess.run([sys.executable, "-I", str(CONTENT), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def ranges_and_stream_2():
    two = lambda seed, identity, off, n: gen.stream(seed, identity, off, n, 2)  # noqa: E731
    h = lambda k: hashlib.sha256(b"s\0/a\0" + str(k).encode()).hexdigest()[:8].encode()  # noqa: E731
    check("stream 2: line 0", two("s", "/a", 0, 64) == b"0000000000000000 " + h(0) + b" /a" + b" " * 35 + b"\n", two("s", "/a", 0, 64))
    check("stream 2: line 9 of block 1", two("s", "/a", 9 * 64, 64) == b"0000000000000240 " + h(1) + b" /a" + b" " * 35 + b"\n")
    check("stream 2: far offset", two("s", "/a", 1 << 44, 26) == b"0000100000000000 " + h((1 << 44) // 512) + b" ")
    whole = two("s", "/a", 0, 5000)
    check("stream 2: an unaligned range and a tail", two("s", "/a", 333, 1111) == whole[333:1444] and two("s", "/a", 4990, 10) == whole[-10:] and two("s", "/a", 7, 0) == b"")
    long = "/" + "d/" * 400 + "x"
    line = two("s", long, 0, 64)
    check("stream 2: an identity longer than a sector is cut, its hash is not", line[26:] == long.encode()[:37] + b"\n" and line[17:25] != two("s", long + "y", 0, 64)[17:25])
    check("stream 2: a cut inside a character keeps the line's length", len(two("s", "/" + "\u00e6" * 40, 0, 128)) == 128 and two("s", "/" + "\u00e6" * 40, 63, 1) == b"\n")
    import zlib
    check("stream 2 compresses", len(zlib.compress(two("s", "/cases/X-001/subject", 0, 1 << 20))) * 15 < 1 << 20)

    size = 3 * 4096 + 100
    content = lambda off, ln, identity="/a", **k: {"offset": off, "length": ln, "kind": "content", "stream": 2, "seed": "s", "identity": identity, **k}  # noqa: E731
    zero = lambda off, ln: {"offset": off, "length": ln, "kind": "zero"}  # noqa: E731
    reads = lambda data: lambda off, n: bytes(data[off:off + n])  # noqa: E731
    differs = lambda data, ranges, n=None: gen.difference(reads(data), size if n is None else n, ranges)  # noqa: E731
    data = two("s", "/a", 0, size)
    check("ranges: the file itself", differs(data, [content(0, size)]) is None)
    for by in (1, 32, 64, 512, 4096):
        check(f"ranges: a shift by {by}", differs(two("s", "/a", by, size), [content(0, size)]) is not None
              and differs(bytes(by) + data[:-by], [content(0, size)]) is not None)
    for unit in (512, 1024, 4096):
        swapped = data[unit:2 * unit] + data[:unit] + data[2 * unit:]
        check(f"ranges: two units of {unit} swapped", differs(swapped, [content(0, size)]) is not None)
    chunk = 4096
    for n in range(2, 8):
        for stripe in range(5):
            at = stripe * n * chunk
            parity = bytes(chunk)
            for c in range(n):
                parity = bytes(x ^ y for x, y in zip(parity, two("s", "/a", at + c * chunk, chunk)))
            row = two("s", "/a", at, n * chunk)
            sectors = [parity[i:i + 512] in (row[j:j + 512] for j in range(0, len(row), 512)) for i in range(0, chunk, 512)]
            for c in range(n):   # the parity read in place of data chunk c, any sector of it
                want = row[c * chunk:(c + 1) * chunk]
                check(f"ranges: parity of {n} chunks, stripe {stripe}, for chunk {c}", not any(sectors) and all(parity[i:i + 512] != want[i:i + 512] for i in range(0, chunk, 512)))
    check("ranges: the old version for the new", differs(data, [content(0, size, "/a#2")])[0] < 64)
    check("ranges: one byte too short", differs(data[:-1], [content(0, size)])[0] == size - 1 and "the end" in differs(data[:-1], [content(0, size)])[1])
    check("ranges: one byte too long", differs(data + b"x", [content(0, size)])[0] == size)
    holed = data[:4096] + bytes(4096) + data[8192:]
    good = [content(0, 4096), zero(4096, 4096), content(8192, size - 8192)]
    check("ranges: content, zero, content", differs(holed, good) is None)
    check("ranges: a zero range read as content, and the reverse", differs(data, good)[0] == 4096 and differs(holed, [content(0, size)])[0] == 4096)
    for by in (1, -1):
        moved = [content(0, 4096 + by), zero(4096 + by, 4096 - by), content(8192, size - 8192)]
        check(f"ranges: a boundary moved by {by}", differs(holed, moved) is not None, moved)
        moved = [content(0, 4096), zero(4096, 4096 + by), content(8192 + by, size - 8192 - by)]
        check(f"ranges: the other boundary moved by {by}", differs(holed, moved) is not None, moved)
    holes = lambda off, n: (_ for _ in ()).throw(AssertionError("a hole was read")) if 4096 <= off < 8192 else holed[off:off + n]  # noqa: E731
    check("ranges: a hole is zero and is not read", gen.difference(holes, size, good, [[4096, 4096]]) is None)
    check("ranges: a hole where content belongs", gen.difference(holes, size, [content(0, size)], [[4096, 4096]])[0] == 4096)
    check("ranges: content from another offset", differs(two("s", "/a", 512, size), [content(0, size, at=512)]) is None)
    other = {"offset": 0, "length": size, "kind": "other", "what": "stale", "sha256": hashlib.sha256(data).hexdigest()}
    check("ranges: other data by its hash or its byte", differs(data, [other]) is None and differs(data[::-1], [other]) is not None
          and differs(b"U" * size, [{"offset": 0, "length": size, "kind": "other", "what": "U", "byte": 0x55}]) is None and differs(data[:-1], [other]) is not None)
    check("ranges: undefined bytes are not compared, their neighbours are",
          differs(b"?" * 10 + data[10:], [{"offset": 0, "length": 10, "kind": "undefined", "why": "w"}, content(10, size - 10)]) is None
          and differs(b"?" * 11 + data[11:], [{"offset": 0, "length": 10, "kind": "undefined", "why": "w"}, content(10, size - 10)])[0] == 10)
    for name, ranges in (("a gap", [content(0, 10), zero(11, size - 11)]), ("an overlap", [content(0, 10), zero(9, size - 9)]), ("an end before the size", [content(0, size - 1)]),
                         ("an end after the size", [content(0, size + 1)]), ("an empty range", [zero(0, 0), content(0, size)]), ("no reason", [{"offset": 0, "length": size, "kind": "undefined"}]),
                         ("no hash", [{"offset": 0, "length": size, "kind": "other", "what": "x"}]), ("an unknown kind", [{"offset": 0, "length": size, "kind": "noise"}]),
                         ("no identity", [{"offset": 0, "length": size, "kind": "content", "seed": "s"}]), ("nothing", [])):
        check(f"ranges refused: {name}", gen.range_problem(ranges, size) is not None and differs(data, ranges) is not None)
    check("ranges: an empty file", gen.range_problem([], 0) is None and gen.difference(reads(b""), 0, []) is None and gen.difference(reads(b"x"), 0, []) is not None)
    with tempfile.TemporaryDirectory() as d:
        f, view = os.path.join(d, "x"), os.path.join(d, "v.jsonl")
        code, out, err = run("write", f, "--seed", "s", "--identity", "/a", "--ranges", f"0:4096,8192:{size - 8192}", "--stream", "2")
        check("write --stream 2 with a hole", code == 0 and Path(f).read_bytes() == holed, err)
        check("check --stream 2", run("check", f, "--seed", "s", "--identity", "/a", "--holes", "4096:4096", "--stream", "2")[0] == 0
              and run("check", f, "--seed", "s", "--identity", "/a", "--holes", "4096:4096")[0] == 1)
        Path(view).write_text('{"fixture": "x"}\n' + json.dumps({"path": "/a", "size": size, "content": {"ranges": good}}) + "\n", encoding="utf-8")
        check("check --view", run("check", f, "--view", view, "--path", "/a")[0] == 0 and run("check", f, "--view", view, "--path", "/b")[0] == 2)
        with open(f, "ab") as x:
            x.write(b"\0")
        code, out, err = run("check", f, "--view", view, "--path", "/a")
        check("check --view: a longer file, one line", code == 1 and len(out.splitlines()) == 1, out + err)


def main():
    check("stream is offset-addressable", gen.stream("s", "/a", 0, 64)[10:40] == gen.stream("s", "/a", 10, 30))
    check("stream across many chunks", gen.stream("s", "/a", 0, 1000)[333:777] == gen.stream("s", "/a", 333, 444))
    check("identity changes the stream", gen.stream("s", "/a", 0, 32) != gen.stream("s", "/b", 0, 32))
    check("seed changes the stream", gen.stream("s", "/a", 0, 32) != gen.stream("t", "/a", 0, 32))
    check("the stream follows the rule", gen.stream("s", "/a", 32, 32) ==
          hashlib.sha256(b"corpus-content/1\0s\0/a\0" + b"1").digest())
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "x")
        code, out, err = run("write", f, "--seed", "s", "--identity", "/x", "--ranges", "0:100,300:50")
        check("write with ranges leaves a hole and sets the size", code == 0 and os.path.getsize(f) == 350 and not out, f"{code} {err}")
        check("check passes with the hole given", gen.check(f, "s", "/x", [(100, 200)]) is None)
        check("check without the hole fails at its start", gen.check(f, "s", "/x", []) == 100)
        code, out, err = run("check", f, "--seed", "t", "--identity", "/x", "--holes", "100:200")
        check("check CLI: another seed is one line, exit 1", code == 1 and len(out.splitlines()) == 1, out + err)
        code, out, err = run("check", f, "--seed", "s", "--identity", "/x", "--holes", "100:200")
        check("check CLI: a match is silent, exit 0", code == 0 and not out, out + err)
        code, out, err = run("write", f, "--seed", "s", "--identity", "/x")
        check("write needs --size or --ranges (exit 2)", code == 2, out + err)
        g = os.path.join(d, "y")
        code, out, err = run("write", g, "--seed", "s", "--identity", "/y", "--size", "3000000")
        check("write --size over a megabyte", code == 0 and gen.check(g, "s", "/y", []) is None and os.path.getsize(g) == 3000000)
        # known answer: the control file of EXT4-EXTENTS-004 in ext4-4k-pilot (4 KiB blocks 0, 2, 4 and 6 written)
        k = os.path.join(d, "control")
        bs = 4096
        code, out, err = run("write", k, "--seed", "ext4-4k-pilot", "--identity", "/cases/EXT4-EXTENTS-004/control",
                             "--ranges", ",".join(f"{b * bs}:{bs}" for b in (0, 2, 4, 6)))
        h = hashlib.sha256(Path(k).read_bytes()).hexdigest()
        check("known answer: ext4-4k-pilot /cases/EXT4-EXTENTS-004/control",
              code == 0 and h == "e5673642430d46afe4b97f79afe14f3fe7b6612c873413f8a7f8864a5bdf7c13", h)
    ranges_and_stream_2()
    print(f"{checks} checks, {failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

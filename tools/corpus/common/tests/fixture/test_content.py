#!/usr/bin/env python3
"""Tests for content.py, the deterministic content generator (fixture.md section 4, `content`): the stream is a function of seed,
identity and offset; `write` leaves holes; `check` verifies outside the holes; and a known answer from the first ext4 fixture
(ext4-4k-pilot, `/cases/EXT4-EXTENTS-004/control`) pins the algorithm, so a change to it cannot pass unnoticed.
Run: python tools/corpus/common/tests/fixture/test_content.py   (stdlib only; exit 1 on a failed expectation)"""
import hashlib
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
    print(f"{checks} checks, {failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()

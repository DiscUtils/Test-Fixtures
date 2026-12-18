#!/usr/bin/env python3
"""Tests of the parts of the ext4 fixture scripts that run without WSL: the content generator (tools/corpus/common/content.py) and
observe.py's second oracle over the tally's facts (tally_ext4.py parses the dump; observe compares), flag names and the checker word.
Run: python .claude/skills/corpus-ext4/scripts/tests/test_observe.py   (stdlib only; exit 1 on a failed expectation)"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

EXT4 = Path(__file__).resolve().parents[1]
# EXT4 is .claude/skills/corpus-ext4/scripts: the repository is the nearest folder above with tools/corpus/common
COMMON = next(p for p in EXT4.parents if (p / "tools" / "corpus" / "common").is_dir()) / "tools" / "corpus" / "common"
sys.path.insert(0, str(EXT4))
sys.path.insert(0, str(COMMON))
import content as gen  # noqa: E402
import observe as ob  # noqa: E402
import tally_ext4 as tx  # noqa: E402

failures = 0


def check(cond, what):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}")
    failures += 0 if cond else 1


# content generator: a function of (seed, identity, offset), holes are zero
check(gen.stream("s", "/a", 0, 64)[10:40] == gen.stream("s", "/a", 10, 30), "stream is offset-addressable")
check(gen.stream("s", "/a", 0, 32) != gen.stream("s", "/b", 0, 32), "identity changes the stream")
check(gen.stream("s", "/a", 0, 32) != gen.stream("t", "/a", 0, 32), "seed changes the stream")
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "x")
    r = subprocess.run([sys.executable, str(COMMON / "content.py"), "write", f, "--seed", "s", "--identity", "/x",
                        "--ranges", "0:100,300:50"], capture_output=True, text=True)
    check(r.returncode == 0 and os.path.getsize(f) == 350, "write with ranges leaves a hole and sets the size")
    check(gen.check(f, "s", "/x", [(100, 200)]) is None, "check passes with the hole given")
    check(gen.check(f, "s", "/x", []) == 100, "check without the hole fails at its start")
    r = subprocess.run([sys.executable, str(COMMON / "content.py"), "check", f, "--seed", "t", "--identity", "/x",
                        "--holes", "100:200"], capture_output=True, text=True)
    check(r.returncode == 1 and r.stdout.count("\n") == 1, "check CLI: another seed is one line, exit 1")

# observe parses no dump output of its own: the dump's values come from the tally's facts
src = (EXT4 / "observe.py").read_text(encoding="utf-8")
check("def parse_stat" not in src and "def parse_dumpe2fs" not in src and "def parse_ex" not in src,
      "observe.py has no dumpe2fs or debugfs parser")

STAT = """Inode: 18   Type: regular    Mode:  0644   Flags: 0x80000
Generation: 1   Version: 0x00000000:00000001
User:     0   Group:     0   Project:     0   Size: 100
File ACL: 0
Links: 1   Blockcount: 8
Fragment:  Address: 0    Number: 0    Size: 0
 ctime: 0x6b1d6286:31872708 -- Sat Dec 12 15:04:38 2026
 atime: 0xdb3aea00:00000000 -- Sun Jul 21 06:28:16 2086
 mtime: 0xdb3aea00:00000000 -- Sun Jul 21 06:28:16 2086
crtime: 0x6b1d6286:2fbec220 -- Sat Dec 12 15:04:38 2026
Size of extra inode fields: 32
Extended attributes:
  user.case (6) = "corpus"
Inode checksum: 0x121a1563
EXTENTS:
(0):32768""".splitlines()
facts, selfinc = tx.parse_stat(STAT, 4096)
tx.parse_ex([" 0/ 0   1/  1     0 -     0 32768 - 32768      1"], facts, 4096)
check(ob.inode_flags(facts) == ["extents"], "inode_flags: the flag tags back as names in bit order")
check(tx.flag_names(0x81000 | 0x400000) == ["index", "extents", "eofblocks"] and tx.flag_names(0x800000) == ["unknown_0x800000"],
      "flag names: named bits by name, unnamed bits as unknown_0x...")
check(tx.iso_ns(ob.time_ns(facts, "mtime")) == "1950-06-15T00:00:00.000000000Z", "time_ns: 1950 from 0xdb3aea00:0")
check(sorted(x["fact"] for x in selfinc) == ["atime", "mtime"], "the 2086 rendering is a dump self-inconsistency (tally_ext4)")
check(ob.leaves_bytes(facts["ext4:extent.tree"], 4096) == [(0, 32768 * 4096, 4096, False)], "leaves_bytes: leaves only, in bytes")

line = {"path": "/cases/EXT4-TIME-002/subject", "type": "file", "mode_octal": "0100644", "owner": {"uid": 0, "gid": 0},
        "size": 100, "nlink": 1, "object": 18, "xattrs": {"user.case": {"bytes": 6, "sha256": "x"}},
        "mtime": "1950-06-15T00:00:00.000000000Z", "atime": "1950-06-15T00:00:00.000000000Z",
        "ctime": tx.iso_ns(ob.time_ns(facts, "ctime")), "btime": tx.iso_ns(ob.time_ns(facts, "crtime")),
        "target": None, "ext4:blocks": 8, "ext4:flags": ["extents"], "ext4:generation": 1, "ext4:projid": 0,
        "ext4:fiemap": [{"logical": 0, "physical": 32768 * 4096, "length": 4096, "flags": ["last"]}], "ext4:fiemap_xattr": []}
vol = {"label": "pilot", "ext4:sb.filesystem_volume_name": "pilot", "ext4:statfs_ffree": 5, "ext4:statfs_bfree": 9,
       "ext4:bg.descriptors": [{"free_inodes": 2, "free_blocks": 4}, {"free_inodes": 3, "free_blocks": 5}]}
check(ob.oracle([line], {18: facts}, vol, 4096) == [], "oracle: the view and the facts agree")
line["size"] = 99
line["ext4:flags"] = ["extents", "immutable"]
check(sorted(x["fact"] for x in ob.oracle([line], {18: facts}, vol, 4096)) == ["flags", "size"],
      "oracle: a size or flag difference is a disagreement")
check([x["fact"] for x in ob.oracle([line], {}, vol, 4096)] == ["stat"], "oracle: an object the facts do not hold")
vol["ext4:statfs_bfree"] = 8
check([x["fact"] for x in ob.oracle([], {}, vol, 4096)] == ["free_blocks"], "oracle: statfs free blocks against the groups' sum")

before = [{"path": "/cases/C-001/subject", "size": 1}]
check(ob.checker_word(0, before, before, "C-001") == "no-change", "checker: exit 0 is no-change")
check(ob.checker_word(1, before, before, "C-001") == "fix-no-loss", "checker: exit 1, same view is fix-no-loss")
check(ob.checker_word(1, before, [], "C-001") == "fix-discards-data", "checker: exit 1, view changed is fix-discards-data")
check(ob.checker_word(4, before, before, "C-001") == "report-only" and ob.checker_word(8, [], [], "C-001") == "abort",
      "checker: exit 4 and 8")
check(all(v[3] == "reader" for v in ob.META.values()), "the view's registry rows are all the driver's (source reader)")

# a refused getxattr (value null, the line's errors name it): the name is compared, not the length
line = dict(line, size=100, **{"ext4:flags": ["extents"]}, xattrs={"user.case": None}, errors={"getxattr:user.case": "ENODATA"})
vol["ext4:statfs_bfree"] = 9
check(ob.oracle([line], {18: facts}, vol, 4096) == [], "oracle: a refused xattr value is no disagreement over its length")

# vmjob.py imports fcntl (Linux only): its pure helper data_ranges is taken from the source
import ast  # noqa: E402
tree = ast.parse((EXT4 / "vmjob.py").read_text(encoding="utf-8"))
ns = {}
exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "data_ranges"], []), "vmjob", "exec"), ns)
dr = ns["data_ranges"]
check(dr([], 10) == [[0, 10]], "data_ranges: no holes is one range of the whole size")
check(dr([[0, 4096], [8192, 4096]], 16384) == [[4096, 4096], [12288, 4096]], "data_ranges: holes at the start and middle")
check(dr([[4096, 1 << 44]], 4096 + (1 << 44)) == [[0, 4096]], "data_ranges: a hole to the end (16 TiB) leaves the head only")
check(dr([[0, 10]], 10) == [], "data_ranges: an all-hole file has no data")

# a logged command's output is kept to its tail, and a command that runs too long is killed with its children (envlib.run_capped)
if os.name == "posix":
    import time  # noqa: E402
    import envlib as el  # noqa: E402
    rc, out, timed_out = el.run_capped([sys.executable, "-c", "import sys\nfor i in range(200000): sys.stdout.write('%08d\\n' % i)"],
                                       dict(os.environ), True, timeout=60, cap=1000)
    check(rc == 0 and not timed_out and out.startswith("[") and "dropped]" in out.splitlines()[0]
          and out.splitlines()[-1] == "00199999" and len(out) < 1100, "run_capped: the output's tail only, the dropped bytes said")
    t0 = time.time()
    rc, out, timed_out = el.run_capped(["sh", "-c", "sh -c 'while :; do echo x; done'; echo after"], dict(os.environ), True,
                                       timeout=2, cap=100)
    check(timed_out and time.time() - t0 < 30 and "after" in out, "run_capped: after the timeout the children are killed, the "
          "command itself goes on to its end")

print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
sys.exit(1 if failures else 0)

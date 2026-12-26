#!/usr/bin/env python3
"""Tests of the parts of the ext4 fixture scripts that run without WSL: the content generator (tools/corpus/common/content.py) and
phase2.py's second oracle over the tally's facts (tally_ext4.py parses the dump; the plug-in compares), flag names, and the engine's
checker word and helpers (tools/corpus/phase2; its own tests are tools/corpus/phase2/tests/).
Run: python .claude/skills/corpus-ext4/scripts/tests/test_observe.py   (stdlib only; exit 1 on a failed expectation)"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

EXT4 = Path(__file__).resolve().parents[1]
# EXT4 is .claude/skills/corpus-ext4/scripts: the repository is the nearest folder above with tools/corpus/common
COMMON = next(p for p in EXT4.parents if (p / "tools" / "corpus" / "common").is_dir()) / "tools" / "corpus" / "common"
ENGINE = COMMON.parent / "phase2"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(COMMON))
import content as gen  # noqa: E402
import envlib as el  # noqa: E402
import observe  # noqa: E402
import tally_ext4 as tx  # noqa: E402

fmt = el.use("ext4")
ob = sys.modules["corpus_phase2_ext4"]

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

# the view of a disk with a log: which volumes are opened to replay it, with what options, and what shows that a recovery ran
dirty = {"ext4:journal.needs_recovery": True, "ext4:sb.feature.has_journal": True, "ext4:jsb.journal_start": 9}
empty = dict(dirty, **{"ext4:jsb.journal_start": 0})
check(fmt.replayed_options(dirty, ["commit=600"]) == ["ro"], "a log that holds something: ro, without noload and the writer's options")
check(fmt.replayed_options(dict(empty), []) is None, "an empty log: nothing to replay")
check(fmt.replayed_options(dict(empty, **{"ext4:sb.first_orphan_inode": 18}), []) is None, "orphans alone: the mount of view_options clears them too")
check(fmt.replayed_options({"ext4:journal.needs_recovery": True, "ext4:journal.external": True}, ["journal_path=/dev/vdb"])
      == ["ro", "journal_path=/dev/vdb"], "an external journal stays named")
check(fmt.replayed_options({"ext4:journal.needs_recovery": True}, []) is None, "no journal, no orphans")
check(fmt.replayed_options(dict(dirty, **{"ext4:jsb.feature.journal_fast_commit": True}), []) == ["rw", "noatime"], "fast commits replay on a read-write mount only")
check(fmt.replayed_options(dict(dirty, **{"ext4:sb.feature.fast_commit": True}), []) == ["ro"], "a journal without fast commits: nothing needs a read-write mount")
check(fmt.replayed_options(dict(dirty, **{"ext4:sb.feature.fast_commit": True}), ["data=journal", "commit=600"]) == ["ro", "data=journal"], "written with data=journal, which keeps fast commits off")
sb = bytearray(1024)
check(ob.not_recovered(bytes(sb)) is None, "a superblock without needs_recovery")
sb[96] = 4
check(ob.not_recovered(bytes(sb)) is not None, "needs_recovery still set: no recovery ran")
done = ["corpus-job: the job starts here", "[ 1.0] EXT4-fs (vda): recovery complete"]
check(ob.not_recovered(bytes(sb), done) is None, "read-write: the feature stays, the line says the recovery ran")
check(ob.not_recovered(bytes(sb), done[:1]) is not None, "read-write without the line: no recovery ran")

# observe parses no dump output of its own: the dump's values come from the tally's facts
src = (ENGINE / "observe.py").read_text(encoding="utf-8") + (EXT4 / "phase2.py").read_text(encoding="utf-8")
check("def parse_stat" not in src and "def parse_dumpe2fs" not in src and "def parse_ex" not in src,
      "observe.py and phase2.py have no dumpe2fs or debugfs parser")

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
check(ob.compare([line], {18: facts}, vol, 4096) == [], "oracle: the view and the facts agree")
line["size"] = 99
line["ext4:flags"] = ["extents", "immutable"]
check(sorted(x["fact"] for x in ob.compare([line], {18: facts}, vol, 4096)) == ["flags", "size"],
      "oracle: a size or flag difference is a disagreement")
check([x["fact"] for x in ob.compare([line], {}, vol, 4096)] == ["stat"], "oracle: an object the facts do not hold")
vol["ext4:statfs_bfree"] = 8
check([x["fact"] for x in ob.compare([], {}, vol, 4096)] == ["free_blocks"], "oracle: statfs free blocks against the groups' sum")
vol["ext4:statfs_bfree"] = 9
link = dict(line, type="symlink", size=4, target="\ufffd\ufffd\ufffdA", target_raw="ff80fe41")
dest = {"ext4:inode.fast_link_dest": "\ufffd\ufffd\ufffdA"}
found = [[x["fact"] for x in ob.compare([link], {18: dict(facts, **dest, **{"ext4:inode.fast_link_dest_raw": r})}, vol, 4096)] for r in ("ff80fe41", "ff81fe41")]
check("target" not in found[0] and "target" in found[1], "oracle: a target that is not UTF-8 is compared by its bytes")
odd = dict(vol, label="a\ufffd", label_raw="61ff", **{"ext4:sb.filesystem_volume_name": "a\ufffd"})
found = [[x["fact"] for x in ob.compare([], {}, dict(odd, **{"ext4:sb.raw_volume_name": r}), 4096)] for r in ("61ff", "61fe")]
check(found == [[], ["label"]], "oracle: a label that is not UTF-8 is compared by its bytes")

before = [{"path": "/cases/C-001/subject", "type": "file", "size": 1}]
check(observe.checker_word("clean", before, before, "C-001") == "no-change", "checker: exit 0 is no-change")
check(observe.checker_word("fixed", before, before, "C-001") == "fix-no-loss", "checker: exit 1, same view is fix-no-loss")
check(observe.checker_word("fixed", before, [], "C-001") == "fix-discards-data", "checker: exit 1, view changed is fix-discards-data")
check(observe.checker_word("report-only", before, before, "C-001") == "report-only" and observe.checker_word("abort", [], [], "C-001") == "abort",
      "checker: exit 4 and 8")


class Runner:   # envlib's tool and run_tool, with a given exit code
    def __init__(self, code):
        self.code, self.argv = code, None

    def tool(self, name):
        return "/pinned/" + name

    def run_tool(self, argv, cwd=None, shown=None):
        self.argv = [str(a) for a in argv]
        return {"argv": shown, "exit": self.code, "output": []}


states = {c: (r["state"], r["repaired"]) for c in (0, 1, 2, 3, 4, 5, 8) for r in [fmt.check(Runner(c), Path("a.dd"), [], {})]}
check(states == {0: ("clean", False), 1: ("fixed", True), 2: ("fixed", True), 3: ("abort", True), 4: ("report-only", False),
                 5: ("abort", True), 8: ("abort", False)}, "e2fsck's exit codes")
run = Runner(0)
shown = fmt.check(run, Path("a.dd"), [(Path("/w/j.dd"), "journal")], {"ext4:journal.external": True})["runs"][0]["argv"]
check(run.argv[3:5] == ["-j", str(Path("/w/j.dd"))] and shown == ["e2fsck", "-f", "-y", "-j", "j.dd", "a.dd"],
      "e2fsck gets the external journal's copy")
check(all(v[3] == "reader" for v in [*fmt.REGISTRY.values(), *observe.REGISTRY.values()]), "the view's registry rows are all the driver's (source reader)")

# a refused getxattr (value null, the line's errors name it): the name is compared, not the length
line = dict(line, size=100, **{"ext4:flags": ["extents"]}, xattrs={"user.case": None}, errors={"getxattr:user.case": "ENODATA"})
vol["ext4:statfs_bfree"] = 9
check(ob.compare([line], {18: facts}, vol, 4096) == [], "oracle: a refused xattr value is no disagreement over its length")

# vmjob.py imports fcntl (Linux only): its pure helper data_ranges is taken from the source
import ast  # noqa: E402
tree = ast.parse((ENGINE / "vmjob.py").read_text(encoding="utf-8"))
ns = {}
exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "data_ranges"], []), "vmjob", "exec"), ns)
dr = ns["data_ranges"]
check(dr([], 10) == [[0, 10]], "data_ranges: no holes is one range of the whole size")
check(dr([[0, 4096], [8192, 4096]], 16384) == [[4096, 4096], [12288, 4096]], "data_ranges: holes at the start and middle")
check(dr([[4096, 1 << 44]], 4096 + (1 << 44)) == [[0, 4096]], "data_ranges: a hole to the end (16 TiB) leaves the head only")
check(dr([[0, 10]], 10) == [], "data_ranges: an all-hole file has no data")

# attribute names as `debugfs stat` prints them (what the tally's facts are keyed by)
check([ob.debugfs_name(k, v) for k, v in (("user.a b", None), ("user.\\xff", {}), ("user.\u00e9", {"bytes": 1}), ("user.\ufffd", {"name_raw": "757365722eff"}))]
      == ["user.a b", "user.\\\\xff", "75 73 65 72 2e c3 a9 ", "75 73 65 72 2e ff "], "the view's attribute names in debugfs' form")

# a logged command's output is kept to its tail, and a command that runs too long is killed with its children (envlib.run_capped)
if os.name == "posix":
    import time  # noqa: E402
    rc, out, timed_out = el.run_capped([sys.executable, "-c", "import sys\nfor i in range(200000): sys.stdout.write('%08d\\n' % i)"],
                                       dict(os.environ), True, timeout=60, cap=1000)
    check(rc == 0 and not timed_out and out.startswith("[") and "dropped]" in out.splitlines()[0]
          and out.splitlines()[-1] == "00199999" and len(out) < 1100, "run_capped: the output's tail only, the dropped bytes said")
    t0 = time.time()
    rc, out, timed_out = el.run_capped(["sh", "-c", "sh -c 'while :; do echo x; done'; echo after"], dict(os.environ), True,
                                       timeout=2, cap=100)
    check(timed_out and time.time() - t0 < 30 and "after" in out, "run_capped: after the timeout the children are killed, the "
          "command itself goes on to its end")

# the driver's lines at warning level or worse, whatever their words, and none that only inform (levels: the v7.3 source)
T = "[    1.500000] "
loud = [T + x for x in (
    "JBD2: Incorrect Journal head block 5, disable journal_cycle_record", "EXT4-fs (vda): feature flags set on rev 0 fs, running e2fsck is recommended",
    "EXT4-fs (vda): warning: mounting fs with errors, running e2fsck is recommended", "EXT4-fs error (device vda): ext4_find_extent:939: inode #21: comm python3: pblk 1620 bad header/extent",
    "EXT4-fs warning (device vda): ext4_dirblock_csum_verify:375: inode #12: comm ls: No space for directory leaf checksum. Please run e2fsck -D.",
    "EXT4-fs (vda): bad geometry: block count 9000 exceeds size of device (2048 blocks)", "EXT4-fs (vda): mount failed", "EXT4-fs (vda): error count since last fsck: 1",
    "JBD2: Out of memory during recovery.", "Aborting journal on device vda-8.", "Quota error (device vda): qtree_read_dquot: Can't read quota structure for id 7",
    "fscrypt (vda, inode 12): Unrecognized or corrupt encryption context", "fs-verity (vda, inode 12): FILE CORRUPTED! pos=0, level=0", "Buffer I/O error on device vda, logical block 9",
    "Buffer I/O error on dev vda, logical block 9, async page read", "VFS: Lookup of 'X.' in ext4 vda would have caused loop")]
silent = [T + x for x in (
    "EXT4-fs (vda): mounted filesystem 5d08f3b7-c2a6-4e91-a47d-93e1b60c8a52 r/w with ordered data mode. Quota mode: none.", "EXT4-fs (vda): unmounting filesystem 5d08f3b7-c2a6-4e91-a47d-93e1b60c8a52.",
    "EXT4-fs (vda): re-mounted 5d08f3b7-c2a6-4e91-a47d-93e1b60c8a52 ro.", "EXT4-fs (vda): recovery complete", "EXT4-fs (vda): INFO: recovery required on readonly filesystem", "EXT4-fs (vda): 1 orphan inode deleted", "EXT4-fs (vda): 2 truncates cleaned up",
    "EXT4-fs (vda): initial error at time 1798063710: ext4_get_journal_inode:5937: inode 8", "EXT4-fs (vda): mounting ext3 file system using the ext4 subsystem",
    "EXT4-fs (vda): Using encoding defined by superblock: utf8-12.1.0 with flags 0x0", "JBD2: Find incomplete commit block in transaction 7 block 3", "EXT4-fs: The data=journal mount option is deprecated and support will be removed in January 2028",
    'EXT4-fs (vda): mounting with "discard" option, but the device does not support discard', "fscrypt: AES-256-XTS using implementation \"xts-aes-vaes-avx512\"", "ext4 filesystem being mounted at /run/m supports timestamps until 2038-01-19 (0x7fffffff)", "virtio_blk virtio2: [vda] 16384 512-byte logical blocks")]
found = el.kernel_problems(loud + silent)
check(found == loud, f"kernel log: warnings and worse, no information: missed {[x for x in loud if x not in found]}, too many {[x for x in found if x in silent]}")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import phase2  # noqa: E402
reformat = phase2.Ext4.check_host_tool
el2 = type("El", (), {"Fatal": RuntimeError, "writer_env": lambda self: {}})()
try:
    reformat(phase2.Ext4(), el2, "mke2fs", ["mke2fs", "x.dd"], {}, "x.dd", None, False)
    bare = False
except RuntimeError:
    bare = True
check(bare and "E2FSPROGS_FAKE_TIME" in reformat(phase2.Ext4(), el2, "mke2fs", ["mke2fs", "x.dd"], {"reformat": True}, "x.dd", None, False),
      "host step: a whole format of $IMG after the first step only with reformat")

print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
sys.exit(1 if failures else 0)

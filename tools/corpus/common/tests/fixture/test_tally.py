#!/usr/bin/env python3
"""Tests for the image tally (tally.py, tally_ext4.py's parsers and vocabulary), the log replay's recipe and placeholders
(replay.py) and the checklist's derived columns (checklist.py), on text and records made here; nothing runs dumpe2fs, debugfs or
the build VM.
Run: python tools/corpus/common/tests/fixture/test_tally.py   (stdlib only; exit 1 on a failed expectation)"""
import sys
import tempfile
import types
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import checklist  # noqa: E402
import replay  # noqa: E402
import tally  # noqa: E402
if not (COMMON / "tally_ext4.py").is_file():
    sys.exit(print("SKIPPED: its example format is ext4, whose corpus is not checked out here (run it on corpus-ext4)"))
import tally_ext4 as t4  # noqa: E402

checks = 0
failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


P = t4.VOLUME_PREFIXES

# ---- rule syntax and evaluation ----------------------------------------------------------------------------------------------------
alts = tally.parse("ext4:sb.feature.inline_data & ext4:inode.type=dir & ext4:inode.flag.inline_data | ext4:extent.depth>=2")
check("parse: two alternatives", len(alts) == 2 and len(alts[0]) == 3, alts)
check("parse: op and value", alts[1][0] == (False, "ext4:extent.depth", ">=", "2"), alts[1])
check("parse: negation", tally.parse("!ext4:sb.feature.has_journal")[0][0] == (True, "ext4:sb.feature.has_journal", None, None))
check("parse: text value with spaces", tally.parse("ext4:sb.journal_backup=inode blocks")[0][0][3] == "inode blocks")
try:
    tally.parse("a && b")
    check("parse: bad atom raises", False)
except ValueError:
    check("parse: bad atom raises", True)

facts = {"volume": {"ext4:sb.feature.inline_data": True, "ext4:sb.block_size": 1024, "ext4:sb.errors_behavior": "remount_read-only"},
         "objects": [{"path": "/a", "ext4:inode.type": "dir", "ext4:extent.depth": 0},
                     {"path": "/b", "ext4:inode.type": "dir", "ext4:inode.flag.inline_data": True},
                     {"path": "/c", "ext4:inode.type": "file", "ext4:extent.depth": 2}]}


def ev(rule):
    where = tally.evaluate_all(tally.parse(rule), facts, P)
    return where[0] if isinstance(where, list) else where


check("evaluate: volume and one object", ev("ext4:sb.feature.inline_data & ext4:inode.type=dir & ext4:inode.flag.inline_data") == "/b")
check("evaluate: atoms must hold on ONE object", ev("ext4:inode.type=dir & ext4:extent.depth>=2") is None)
check("evaluate: numeric compare", ev("ext4:inode.type=file & ext4:extent.depth>=2") == "/c" and ev("ext4:extent.depth>2") is None)
check("evaluate: volume only", ev("ext4:sb.block_size=1024") == "volume" and ev("ext4:sb.block_size=0x400") == "volume")
check("evaluate: text case-blind", ev("ext4:sb.errors_behavior=Remount_Read-Only") == "volume")
check("evaluate: negated volume atom", ev("!ext4:sb.feature.has_journal & ext4:inode.type=file") == "/c")
check("evaluate: negated comparison holds where the fact is absent", ev("!ext4:inode.type=dir & !ext4:inode.device_encoding=new") == "/c")
check("evaluate: an alternative holds", ev("ext4:sb.feature.bigalloc | ext4:inode.type=file") == "/c")
check("evaluate: missing numeric fact fails", ev("ext4:sb.cluster_size>=1") is None)

# A rule's atoms are split into volume and object atoms by name: the superblock, journal superblock, group, volume, journal and MMP
# structures are the volume's; the inode, extent, block map, symlink, xattr, ACL and directory structures are an object's.
volume_atoms = ["ext4:sb.feature.bigalloc", "ext4:sb.block_size", "ext4:jsb.feature.journal_64bit", "ext4:bg.flag.block_uninit",
                "ext4:bg.backup_sb", "ext4:vol.groups", "ext4:journal.commits", "ext4:mmp.sequence"]
object_atoms = ["ext4:inode.flag.extents", "ext4:inode.type", "ext4:extent.depth", "ext4:blockmap.ind", "ext4:symlink.kind",
                "ext4:xattr.ns.user", "ext4:acl.access", "ext4:dir.htree"]
check("volume and object atoms are told apart by the name under the scheme",
      all(tally.is_volume(n, P) for n in volume_atoms) and not any(tally.is_volume(n, P) for n in object_atoms),
      [n for n in volume_atoms if not tally.is_volume(n, P)] + [n for n in object_atoms if tally.is_volume(n, P)])

rules = {"A": ("ext4:inode.type=file & ext4:extent.depth>=2", ""), "B": ("-", "not visible: x"), "C": ("ext4:sb.feature.bigalloc", ""),
         "D": ("bad && x", "")}
check("match: cases with a rule only", tally.match(facts, rules, P) == {"A": "/c"}, tally.match(facts, rules, P))
check("found_all: every object that satisfies a rule",
      tally.found_all(facts, {"X": ("ext4:inode.type=dir", ""), "V": ("ext4:sb.block_size=1024", "")}, P)
      == {"V": "volume", "X": ["/a", "/b"]})
check("preferred: the case's own subject, else under its folder, else the first",
      tally.preferred("E-001", ["/x", "/cases/E-001/subject"]) == "/cases/E-001/subject"
      and tally.preferred("E-001", ["/x", "/cases/E-001/d"]) == "/cases/E-001/d" and tally.preferred("E-001", ["/x", "/y"]) == "/x")
check("held: count 1 or more", tally.held({"A": {"count": 2}, "B": {"count": 0}, "C": {}}) == {"A"})
def paths(*objects):
    try:
        return len(tally.file_facts(type("Part", (), {"facts": staticmethod(lambda d: {"volume": {}, "objects": list(objects)})}), "x-img0.dd", [])["objects"])
    except tally.Fatal as e:
        return str(e)


check("objects: two with one path, or one without, stop the tally", paths({"path": "/a"}, {"path": "/b"}) == 2 and "'/a'" in str(paths({"path": "/a"}, {"path": "/a"}))
      and "None" in str(paths({"path": "/a"}, {})))
aims = lambda *ids: {"catalog": "e", "log": [{"cases_introduced": list(ids)}]}  # noqa: E731
folder_part = tally.plugin
tally.plugin = lambda fs: types.SimpleNamespace()
got = tally.elsewhere("e", {"A-001": {"at": "/cases/B-001/subject", "count": 2}, "B-001": {"at": "/cases/B-001/subject", "count": 2}, "C-001": {"at": "volume", "count": 1},
                       "D-001": {"at": "/cases/D-001/dir/x", "count": 1}, "E-001": {"at": "/x", "count": 1}, "F-001": {"at": "volume", "count": 0},
                       "G-001": {"at": "/x", "count": 1}}, aims("A-001", "B-001", "C-001", "D-001", "E-001", "F-001"),
                      {f"/cases/{c}-001/subject" for c in "ABCDFG"}, True, None)
check("elsewhere: a case with a subject of its own held only by another object", got == ({"A-001": "/cases/B-001/subject"}, 3), got)
# LVM-like: objects that are no files, several to a volume, and no folders under /cases
segments = {"volume": {}, "objects": [{"path": p, "e:seg.n": n} for p, n in (("/vg/a-001", 1), ("/vg/a-001#2", 2), ("/vg/b-001", 1), ("/vg/b-001#2", 3), ("/vg/x", 9))]}
seg_rules = {"A-001": ("e:seg.n>=2", ""), "B-001": ("e:seg.n=2", ""), "C-001": ("e:seg.n=9", ""), "D-001": ("-", "")}
at_first = {c: {"at": "/vg/a-001#2", "count": 1} for c in ("A-001", "B-001", "C-001")}
look = lambda: tally.elsewhere("e", at_first, aims("A-001", "B-001", "C-001", "D-001"), set(), False, lambda: segments, seg_rules)  # noqa: E731
check("elsewhere: nothing says which objects are a case's own: not checked", look() is None)
tally.plugin = lambda fs: types.SimpleNamespace(VOLUME_PREFIXES=(), own_paths=lambda c, objects: [o["path"] for o in objects if o["path"].split("#")[0] == "/vg/" + c.lower()])
check("elsewhere: the part's own_paths; a case without an object of its own is not looked at", look() == ({"B-001": "/vg/a-001#2"}, 2), look())
got = tally.compute_cases("e", "e-a-b", [("i", segments)], {"B-001": ("e:seg.n>=2", ""), "Z-001": ("e:seg.n>=2", "")}, [])
check("cases: the case's own object goes before another's", {c: (e["at"], e["count"]) for c, e in got.items()} == {"B-001": ("/vg/b-001#2", 3), "Z-001": ("/vg/a-001#2", 3)}, got)
# a wrong checksum: on objects, on a structure of the volume (a list that names each), and which case explains it
sums = {"volume": {"e:sb.bad": ["agf 0", "inode 7"], "e:sb.log_bad": False},
        "objects": [{"path": "/vg/a-001", "e:sum.made": True}, {"path": "/vg/b-001", "e:sum.made": True, "e:sum.ok": True}, {"path": "/vg/c-001", "e:tag": ["place", "CRC"]}, {"path": "/i7"}]}
sum_part = types.SimpleNamespace(VOLUME_PREFIXES=("e:sb.",), WRONG_CHECKSUMS=("e:sum.made & !e:sum.ok | e:tag~crc", "e:sb.bad", "e:sb.log_bad"), CHECKSUM_CASES={"A-001"},
                                 checksum_path=lambda entry, objects: "/i7" if entry == "inode 7" else None,
                                 own_paths=lambda c, objects: [o["path"] for o in objects if o["path"] == "/vg/" + c.lower()])
sum_rules = {"A-001": ("!e:sum.ok", ""), "B-001": ("!e:sum.ok", ""), "C-001": ("e:tag", ""), "V-001": ("e:sb.bad", ""), "I-001": ("e:sum.made", "")}
stale = lambda *aimed, about=(): tally.stale_checksums("e", aims(*aimed), [("i", sums), ("j", None)], set(about), sum_rules)  # noqa: E731
check("checksums: nothing names the facts: not checked", stale() is None)
tally.plugin = lambda fs: sum_part
every = ["i: wrong checksum at /vg/a-001: e:sum.made & !e:sum.ok", "i: wrong checksum at /vg/c-001: e:tag~crc", "i: wrong checksum: e:sb.bad agf 0",
         "i: wrong checksum at /i7: e:sb.bad inode 7"]
check("checksums: each wrong one is named", stale() == every, stale())
check("checksums: a case about one, on its own object; one that is only held, or is about something else, explains nothing",
      stale("A-001") == every[1:] and stale("B-001", about=["A-001"]) == every and stale("C-001") == every, stale("A-001"))
check("checksums: rule-ok.tsv names the case", stale("C-001", about=["C-001"]) == [every[0], *every[2:]], stale("C-001", about=["C-001"]))
check("checksums: a case of another object does not explain it", stale("I-001", about=["I-001"]) == every[1:], stale("I-001", about=["I-001"]))
check("checksums: of the volume's structures, a case whose rule names the fact", stale("V-001", about=["V-001"]) == every[:2], stale("V-001", about=["V-001"]))
sum_part.VOCABULARY = [("e:sum.", "object"), ("e:tag", "object"), ("e:sb.", "volume")]
known = tally.check_rules({}, sum_part, "e")
sum_part.WRONG_CHECKSUMS = ("e:sun.made", "a b")
check("checksums: a misspelt fact is a bad rule", known == [] and len(tally.check_rules({}, sum_part, "e")) == 2, (known, tally.check_rules({}, sum_part, "e")))
sum_part.WRONG_CHECKSUMS = ()
check("checksums: a format without any", stale() == [])
tally.plugin = folder_part
bad = tally.check_rules({"A": ("ext4:inode.type=file & ext4:nonsense_fact", ""), "B": ("-", ""), "C": ("ext4:sb.anything=1", ""),
                         "E": ("sb.block_size=1024", ""), "F": ("ext4:sb.feature.", "")}, t4, "ext4")
check("check-rules: unknown fact, '-' without a reason, a name without the catalog prefix, a bare family",
      len(bad) == 4 and any("nonsense_fact" in b for b in bad) and any("does not start with" in b for b in bad), bad)

# ---- the vocabulary: one scheme, one source -----------------------------------------------------------------------------------------
names = [v[0] for v in t4.VOCABULARY]
check("vocabulary: every name is ext4:<structure>.<field>", all(re.match(r"^ext4:[a-z]+\.[a-z0-9_.]*$", n) for n in names)
      if (re := __import__("re")) else False, [n for n in names if not n.startswith("ext4:")])
check("vocabulary: no name twice", len(names) == len(set(names)))
check("vocabulary: scope and source", all(s in ("volume", "object") and src in ("read", "computed") for _, s, src, _ in t4.VOCABULARY))
check("vocabulary: a volume name has a volume prefix, an object name has none",
      all(tally.is_volume(n, P) == (s == "volume") for n, s, _, _ in t4.VOCABULARY),
      [n for n, s, _, _ in t4.VOCABULARY if tally.is_volume(n, P) != (s == "volume")])
md = t4.facts_md()
check("facts.md: generated from the vocabulary, one row per name", all(f"| `{n}` |" in md for n in names) and "do not edit" in md)

# ---- ext4 parsers ------------------------------------------------------------------------------------------------------------------
DUMPE2FS = """Filesystem volume name:   x
Filesystem UUID:          <none>
Filesystem features:      has_journal ext_attr extent 64bit flex_bg sparse_super metadata_csum
Filesystem flags:         signed_directory_hash
Default mount options:    user_xattr acl
Filesystem state:         clean with errors
Errors behavior:          Remount read-only
Filesystem revision #:    1 (dynamic)
Inode count:              64
Block count:              300
Free blocks:              100
Free inodes:              50
First block:              1
Block size:               1024
Group descriptor size:    64
Blocks per group:         100
Inodes per group:         16
Filesystem created:       Thu Jan  1 00:00:00 2026
Last mount time:          n/a
Journal features:         journal_64bit journal_checksum_v3
Journal start:            7
Total journal size:       1024k


Group 0: (Blocks 1-100) csum 0x1 [ITABLE_ZEROED]
  Primary superblock at 1, Group descriptors at 2-2
  50 free blocks, 10 free inodes, 2 directories, 10 unused inodes
  Free inodes: 7-16
Group 1: (Blocks 101-200) csum 0x2 [INODE_UNINIT, BLOCK_UNINIT]
  Backup superblock at 101, Group descriptors at 102-102
  50 free blocks, 16 free inodes, 0 directories, 16 unused inodes
  Free inodes: 17-32
Group 2: (Blocks 201-299) csum 0x3 [INODE_UNINIT]
  0 free blocks, 24 free inodes, 0 directories, 16 unused inodes
  Free inodes: 33-48
"""
vol = {}
groups = t4.parse_dumpe2fs(DUMPE2FS, vol)
check("dumpe2fs: features", vol.get("ext4:sb.feature.metadata_csum") and vol.get("ext4:sb.feature.64bit"), vol)
check("dumpe2fs: flags, default options, state", vol.get("ext4:sb.flag.signed_directory_hash")
      and vol.get("ext4:sb.default_mount_option.acl") and vol.get("ext4:sb.state.clean") and vol.get("ext4:sb.state.errors")
      and "ext4:sb.state.not_clean" not in vol)
check("dumpe2fs: each line once: no list beside the tags", "ext4:sb.filesystem_features" not in vol
      and "ext4:jsb.journal_features" not in vol and "ext4:sb.filesystem_state" not in vol)
check("dumpe2fs: numbers, words, times, none", vol.get("ext4:sb.block_size") == 1024
      and vol.get("ext4:sb.errors_behavior") == "remount_read-only" and vol.get("ext4:sb.filesystem_revision") == 1
      and vol.get("ext4:sb.filesystem_created") == "2026-01-01T00:00:00.000000000Z" and vol.get("ext4:sb.last_mount_time") is None
      and "ext4:sb.last_mount_time" in vol and vol.get("ext4:sb.filesystem_uuid") is None, vol)
check("dumpe2fs: the journal section is ext4:jsb.*", vol.get("ext4:jsb.feature.journal_checksum_v3")
      and vol.get("ext4:jsb.journal_start") == 7 and vol.get("ext4:jsb.total_journal_size") == 1024 and "ext4:sb.journal_start" not in vol)
check("dumpe2fs: group header line is not a group", "ext4:sb.group_descriptor_size" in vol and vol.get("ext4:vol.groups") == 3)
check("dumpe2fs: group descriptors", [g["group"] for g in groups] == [0, 1, 2] and groups[1]["superblock"] == {"kind": "backup", "block": 101}
      and groups[0]["free_inode_ranges"] == [[7, 16]] and vol["ext4:bg.descriptors"] is groups, groups[1])
check("dumpe2fs: group flags, lowercase", vol.get("ext4:bg.flag.block_uninit") and vol.get("ext4:bg.flag.inode_uninit")
      and vol.get("ext4:bg.backup_sb") == 1)
check("dumpe2fs: backup layout and short last group", vol.get("ext4:vol.backup_layout") == "sparse"
      and vol.get("ext4:vol.last_group_short"), vol.get("ext4:vol.backup_layout"))
check("dumpe2fs: free counts match", vol.get("ext4:vol.free_counts_match"))
check("dumpe2fs: no dropped fact", not any(k in vol for k in ("ext4:vol.bytes", "ext4:vol.inodes_used")))
check("powers of 3, 5, 7", t4.powers_357(30) == {1, 3, 5, 7, 9, 25, 27})

STAT = """Inode: 34   Type: regular    Mode:  4644   Flags: 0x10080000
Generation: 357301207    Version: 0x00000000:00000003
User:  1000   Group:     0   Project:     7   Size: 5000
File ACL: 1722
Links: 2   Blockcount: 24
Fragment:  Address: 0    Number: 0    Size: 0
 ctime: 0x6b1daa93:2be38ea4 -- Sat Dec 12 20:12:03 2026
 atime: 0xdb3aea00:00000000 -- Fri Jul 21 06:28:16 2086
 mtime: 0x7fffffff:00000001 -- x
crtime: 0x6b1daa93:00000000 -- Sat Dec 12 20:12:03 2026
Size of extra inode fields: 32
Extended attributes:
  user.big (5000)
  system.posix_acl_access (28) = 01 00 00 00 01 00 06 00 02 00 04 00 e8 03 00 00 04 00 04 00 10 00 04 00 20 00 04 00
Inode checksum: 0xb29291e1
EXTENTS:
(0):1214
"""
o, selfinc = t4.parse_stat(STAT.splitlines(), 1024)
check("stat: number, type, mode, setuid", o.get("ext4:inode.number") == 34 and o.get("ext4:inode.type") == "file"
      and o.get("ext4:inode.mode") == 0o4644 and o.get("ext4:inode.setuid"), o)
check("stat: flags as tags", o.get("ext4:inode.flag.extents") and o.get("ext4:inode.flag.inline_data")
      and "ext4:inode.flag.index" not in o and "ext4:inode.flags" not in o)
check("stat: size from the User line, not the Fragment line", o.get("ext4:inode.size") == 5000, o.get("ext4:inode.size"))
check("stat: numbers", o.get("ext4:inode.uid") == 1000 and o.get("ext4:inode.projid") == 7 and o.get("ext4:inode.file_acl") == 1722
      and o.get("ext4:inode.links") == 2 and o.get("ext4:inode.version") == 3 and o.get("ext4:inode.checksum") == 0xb29291e1)
check("stat: times decoded once, with their extra words", o.get("ext4:inode.atime") == 0xdb3aea00 - (1 << 32)
      and o.get("ext4:inode.mtime") == 0x7fffffff + (1 << 32) and o.get("ext4:inode.mtime_extra") == 1
      and o.get("ext4:inode.times.pre1970") and o.get("ext4:inode.times.post2038") and o.get("ext4:inode.times.nsec")
      and o.get("ext4:inode.times.epoch_bits"), o)
check("stat: a rendering that contradicts its raw field (1950 shown as 2086)", [x["fact"] for x in selfinc] == ["atime"]
      and selfinc[0]["decoded"] == "1950-06-15T00:00:00.000000000Z" and selfinc[0]["raw"] == "0xdb3aea00:00000000", selfinc)
check("stat: xattrs once, the computed counts", o.get("ext4:inode.xattrs", {}).get("user.big") == {"bytes": 5000, "shown": None}
      and o.get("ext4:xattr.ns.user") and o.get("ext4:xattr.ns.system.posix_acl_access") and o.get("ext4:xattr.count") == 2)
check("stat: ACL decoded", o.get("ext4:acl.access") and o.get("ext4:acl.named_user") and o.get("ext4:acl.mask")
      and o.get("ext4:acl.entries") == 5, o)
check("stat: the map", o.get("ext4:inode.map_kind") == "extents" and o.get("ext4:inode.map") == ["(0):1214"]
      and "ext4:inode.unparsed" not in o, o.get("ext4:inode.unparsed"))

blk, _ = t4.parse_stat("""Inode: 12   Type: regular    Mode:  0644   Flags: 0x0
User:     0   Group:     0   Size: 300000
Links: 1   Blockcount: 600
BLOCKS:
(0-11):100-111, (IND):112, (12-200):113-301, (DIND):302, (IND):303, (268-299):304-335
TOTAL: 300
""".splitlines(), 1024)
check("stat: block map with ind, dind and a hole", blk.get("ext4:inode.map_kind") == "blocks" and blk.get("ext4:blockmap.ind")
      and blk.get("ext4:blockmap.dind") and blk.get("ext4:blockmap.hole") and "ext4:blockmap.tind" not in blk, blk)
dev, _ = t4.parse_stat("""Inode: 13   Type: character special    Mode:  0644   Flags: 0x0
User:     0   Group:     0   Size: 0
Links: 1   Blockcount: 0
(New-style) Device major/minor number: 04:05 (hex 04:05)
""".splitlines(), 1024)
check("stat: a device node", dev.get("ext4:inode.type") == "chardev" and dev.get("ext4:inode.device_major") == 4
      and dev.get("ext4:inode.device_encoding") == "new", dev)
link, _ = t4.parse_stat("""Inode: 14   Type: symlink    Mode:  0777   Flags: 0x0
User:     0   Group:     0   Size: 12
Links: 1   Blockcount: 0
Fast link dest: "short-target"
""".splitlines(), 1024)
check("stat: a fast symlink", link.get("ext4:symlink.kind") == "fast" and link.get("ext4:symlink.target_len") == 12
      and link.get("ext4:inode.fast_link_dest") == "short-target", link)
raw, _ = t4.parse_stat(b"""Inode: 14   Type: symlink    Mode:  0777   Flags: 0x0
User:     0   Group:     0   Size: 4
Links: 1   Blockcount: 0
Fast link dest: "\xff\x80\xfeA"
""".decode("utf-8", "surrogateescape").splitlines(), 1024)
check("stat: a fast symlink's target that is not UTF-8", raw.get("ext4:inode.fast_link_dest") == "\ufffd\ufffd\ufffdA"
      and raw.get("ext4:inode.fast_link_dest_raw") == "ff80fe41" and raw.get("ext4:symlink.target_len") == 4
      and "ext4:inode.fast_link_dest_raw" not in link, raw)
with tempfile.TemporaryDirectory() as td:
    names = []
    for label in (b"a\xffb", b"kitchen"):
        sb = bytearray(1024)
        sb[56:58], sb[120:136] = b"\x53\xef", label.ljust(16, b"\0")
        Path(td, "i").write_bytes(bytes(1024) + sb)
        got = {}
        t4.raw_superblock(Path(td, "i"), got)
        names.append(got.get("ext4:sb.raw_volume_name"))
    check("superblock: a volume name that is not UTF-8", names == ["61ff62", None], names)

ex = {"ext4:inode.size": 3 * 1024 * 1024, "ext4:inode.type": "file"}
t4.parse_ex(""" Level Entries       Logical      Physical Length Flags
 0/ 1   1/  1     0 - 4294967295  2000            3073
 1/ 1   1/  2     0 -  1023  3000 -  4023   1024 Uninit
 1/ 1   2/  2  2048 -  3071  5000 -  6023   1024
""".splitlines(), ex, 1024)
check("ex: tree, depth, leaves, unwritten, hole", ex.get("ext4:extent.depth") == 1 and ex.get("ext4:extent.leaves") == 2
      and len(ex.get("ext4:extent.tree")) == 3 and ex["ext4:extent.tree"][0]["physical"] == [2000, None]
      and ex.get("ext4:extent.unwritten") and ex.get("ext4:extent.hole") and "ext4:extent.beyond_eof" not in ex, ex)

d = {}
t4.names(d, [(12, "a"), (13, "..."), (14, "Name"), (15, "name"), (16, "café")])
check("names: lengths, dot-like, case variants, non-ASCII", d.get("ext4:dir.name_len_min") == 1 and d.get("ext4:dir.name.dotlike")
      and d.get("ext4:dir.name.case_variants") and d.get("ext4:dir.name.non_ascii") and d.get("ext4:dir.entries") == 5, d)
check("ls -p", t4.parse_ls(["/13/040755/0/0/.//", "/2/040755/0/0/..//", "/14/100644/0/0/f/100/"]) == [(14, "f")])


def dirent(ino, rec, name, ftype=1):
    return ino.to_bytes(4, "little") + rec.to_bytes(2, "little") + bytes([len(name), ftype]) + name + bytes(rec - 8 - len(name))


blk = dirent(2, 12, b".", 2) + dirent(2, 12, b"..", 2) + dirent(14, 160, b"\x9a\x00" + b"c" * 147) + dirent(0, 4096 - 184 - 12, b"") \
    + (0).to_bytes(4, "little") + (12).to_bytes(2, "little") + bytes([0, 0xDE]) + bytes(4)
check("dirent name lengths: a ciphertext name with a NUL byte counts whole; ., .., free and tail entries skipped",
      t4.dirent_name_lengths(blk, 4096) == [149], t4.dirent_name_lengths(blk, 4096))
long = b"n" * 300   # name_len holds 300 % 256 = 44; the rest of the name follows, then the zero padding
blk2 = dirent(2, 12, b".", 2) + dirent(2, 12, b"..", 2) \
    + (15).to_bytes(4, "little") + (312).to_bytes(2, "little") + bytes([44, 1]) + long + bytes(4) \
    + dirent(16, 4096 - 24 - 312, b"short\x01\x02")
check("dirent name lengths: a name of 300 bytes (name_len 44) counts 300; bytes past a short name that are not 256 more stay out",
      t4.dirent_name_lengths(blk2, 4096) == [300, 7], t4.dirent_name_lengths(blk2, 4096))
check("long name length: a 4-byte excess is not a long name", t4.long_name_length(dirent(17, 20, b"ab") [:10] + b"cdef" + bytes(6),
                                                                                    0, 20, 2) == 2)
hx = t4.hexdump_bytes(["0000  c03b 3998 0000 0004 0000 0000 0000 0000  .;9.............", "*",
                       "0120  0400 0000 0000 0000 0000 0000 0000 0000  ................"])   # debugfs offsets: octal
check("hexdump_bytes: a * line repeats up to the next (octal) offset", len(hx) == 0x60 and hx[:4] == b"\xc0\x3b\x39\x98"
      and hx[0x10:0x20] == hx[0:0x10] and hx[0x54:0x58] == bytes(4), len(hx))
d = {}
t4.names(d, [(14, "\udc9a")], raw_lens=[149])
check("names: an encrypted directory takes the raw name lengths", d.get("ext4:dir.name_len_max") == 149, d)
h = {}
t4.parse_htree(["Root node dump:", "\t Reserved zero: 0", "\t Hash Version: 1", "\t Info length: 8", "\t Indirect levels: 1"], h)
check("htree", h.get("ext4:dir.htree") and h.get("ext4:dir.htree_levels") == 1 and h.get("ext4:dir.htree_hash") == 1, h)
x = {}
t4.parse_idump(["offset = 4 (0004), hash = 0, name_len = 3, name_index = 1", "value_offset = 0 (0004), value_inum = 36"], x)
t4.parse_block(["magic = ea020000, length = 4096", "refcount = 2, blocks = 1"], x)
check("xattr locations", x.get("ext4:xattr.ibody") and x.get("ext4:xattr.ea_inode") and x.get("ext4:xattr.block")
      and x.get("ext4:xattr.shared"), x)
rf = t4.readme_facts(dict(vol, **{"ext4:sb.inode_size": 256, "ext4:jsb.total_journal_blocks": 1024}))
check("readme facts: block size, inode size, features, journal", rf.startswith("ext4 with 1 KiB blocks, 256-byte inodes; features ")
      and "metadata_csum" in rf and rf.endswith("a journal of 1024 blocks"), rf)

# ---- replay recipe and placeholders ----------------------------------------------------------------------------------------------
IMG = "$WORK/s-img0.dd"


def run(argv, on="linux-host", exit=0, t="1"):
    return {"timestamp": t, "on": on, "kind": "run", "argv": argv, "exit": exit}


build = {"log": [run(["truncate", "-s", "1M", IMG], t="01"), run(["env", "mkfs.ext4", IMG], exit=1, t="02"),
                 run(["truncate", "-s", "2M", IMG], t="03"), run(["env", "mkfs.ext4", IMG], t="04"),
                 run(["$TOOLS/vm/vm-run.sh", "--disk", IMG], t="05"),
                 run(["mount", "/dev/vda", "$MOUNT"], on="build-vm", t="06"), run(["mkdir", "$MOUNT/cases"], on="build-vm", t="07"),
                 {"timestamp": "08", "on": "linux-host", "kind": "note", "text": "x"},
                 run(["bash", "$REPO/catalog/ext4/triggers/X.post.sh"], t="09")]}
image, steps = replay.recipe(build)
check("recipe: from the last truncate", image == "s-img0.dd" and steps[0] == ("host", build["log"][2]), steps[:1])
check("recipe: a VM boot holds its entries", steps[2][0] == "vm" and [e["argv"][0] for e in steps[2][1]] == ["mount", "mkdir"], steps)
check("recipe: to the log's last step", steps[-1][1]["argv"][0] == "bash" and len(steps) == 4, len(steps))
# a build restarted after ENOSPC: the failed boot's last entries (the VM's clock ahead) sort after the new truncate and even
# after the next vm-run.sh call's start; every boot starts with its mount
restarted = {"log": [run(["truncate", "-s", "1M", IMG], t="01"), run(["env", "mkfs.ext4", IMG], t="02"),
                     run(["$TOOLS/vm/vm-run.sh", "--disk", IMG], exit=1, t="03"), run(["mount", "/dev/vda", "$MOUNT"], on="build-vm", t="04"),
                     run(["truncate", "-s", "2M", IMG], t="05"), run(["touch", "$MOUNT/a/b"], on="build-vm", t="06"),
                     run(["env", "mkfs.ext4", IMG], t="07"), run(["$TOOLS/vm/vm-run.sh", "--disk", IMG], t="08"),
                     run(["touch", "$MOUNT/a/c"], on="build-vm", t="09"), run(["mount", "/dev/vda", "$MOUNT"], on="build-vm", t="10"),
                     run(["mkdir", "$MOUNT/a"], on="build-vm", t="11"),
                     run(["$TOOLS/vm/vm-run.sh", "--disk", IMG], exit=1, t="12"), run(["umount", "$MOUNT"], on="build-vm", t="13"),
                     run(["mount", "/dev/vda", "$MOUNT"], on="build-vm", t="14")]}
_, steps = replay.recipe(restarted)
check("recipe: a VM entry belongs to the boot whose mount came before it; a failed boot's entries are dropped",
      [w for w, _ in steps] == ["host", "host", "vm"] and [e["argv"][0] for e in steps[2][1]] == ["mount", "mkdir", "umount"], steps)
vals ={"REPO": "/r", "WORK": "/w/s", "TOOLS": "/opt/c"}
check("replay: placeholders put back", replay.real_paths("$WORK/s-img0.dd", vals) == "/w/s/s-img0.dd"
      and replay.real_paths("$TOOLS/vm/vm-run.sh", vals) == "/opt/c/vm/vm-run.sh" and replay.real_paths("$WORKS", vals) == "$WORKS"
      and replay.real_paths("x=$REPO", vals) == "x=/r")

# ---- checklist columns -------------------------------------------------------------------------------------------------------------
check("origin", checklist.origin({"build": [{"by": "field-edit"}]}, "case") == "field-edit"
      and checklist.origin({"build": [{"by": "writer", "writer": "ext4 driver", "era": "older: v4.4"}]}, "case") == "old"
      and checklist.origin({"build": [{"by": "writer", "writer": "FreeBSD ext2fs", "era": "latest"}]}, "case") == "foreign"
      and checklist.origin({}, "invariant") == "broken")
checklist.load_plugin_names("ext4")
check("scope from the rule", checklist.scope({}, "ext4:sb.feature.bigalloc", P) == "volume"
      and checklist.scope({}, "ext4:sb.feature.x & ext4:inode.type=dir", P) == "object"
      and checklist.scope({"applies_to": ["superblock"]}, "-", P) == "volume")

# ---- a fixture's files: the manifest's images and roles; rematch -----------------------------------------------------------------
import json  # noqa: E402
import os  # noqa: E402
import contextlib  # noqa: E402
import io  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    store, repo = tmp / "store", tmp / "repo"
    (store / "tfake").mkdir(parents=True)
    (repo / "images" / "tfake").mkdir(parents=True)
    (repo / "catalog" / "tfake").mkdir(parents=True)
    os.environ["CORPUS_IMAGE_STORE"] = str(store)
    saved_repo, saved_plugin = tally.REPO, tally.plugin
    tally.REPO = repo
    fake = types.SimpleNamespace(VOLUME_PREFIXES=("tfake:sb.",), TALLY_ROLES=("image", "journal"),
                                 facts=lambda p: {"volume": {"tfake:sb.feature." + p.read_text(): True}, "objects": [],
                                                  "errors": [], "self_inconsistent": []})
    tally.plugin = lambda fs: fake
    try:
        (store / "tfake" / "s-img0.dd").write_text("main")
        (store / "tfake" / "s-img1.dd").write_text("jdev")
        (store / "tfake" / "s-img2.dd").write_text("main")
        man = repo / "images" / "tfake" / "s.manifest.json"
        man.write_text(json.dumps({"images": [{"file": "s-img1.dd", "role": "journal"}, {"file": "s-img0.dd", "role": "image"},
                                              {"file": "s-img2.dd", "role": "parent"}]}))
        files = tally.fixture_images("tfake", "s")
        check("images: from the manifest, the `image` file first", [(p.name, r) for p, r in files]
              == [("s-img0.dd", "image"), ("s-img1.dd", "journal"), ("s-img2.dd", "parent")], files)
        rules = repo / "catalog" / "tfake" / "case-rules.tsv"
        rules.write_text("id\trule\tnote\nA\ttfake:sb.feature.main\t\nB\ttfake:sb.feature.jdev\t\nC\ttfake:sb.feature.none\t\n")
        out, dest, got_facts = tally.tally_fixture("tfake", "s", aimed=["C", "D"], proofs={"A": {"contains": ["x"]}},
                                                   variants={"A": {"block size": "1024"}})
        check("tally: cases per walked file; `file` only when it is not the `image` file",
              {c: (e.get("file"), e["at"], e.get("count")) for c, e in out["cases"].items()}
              == {"A": (None, "volume", 1), "B": ("s-img1.dd", "volume", 1), "C": (None, "volume", 0), "D": (None, "volume", None)},
              out["cases"])
        check("tally: proof and variant on the entry", out["cases"]["A"].get("proof") == {"contains": ["x"]}
              and out["cases"]["A"].get("variant") == {"block size": "1024"}, out["cases"]["A"])
        check("tally: every file listed with role, no size, no hash, only TALLY_ROLES walked",
              [(e["file"], e["role"], e["tallied"], "sha256" in e or "bytes" in e) for e in out["images"]]
              == [("s-img0.dd", "image", True, False), ("s-img1.dd", "journal", True, False), ("s-img2.dd", "parent", False, False)],
              out["images"])
        check("tally: no rules hash", "tally_keys_sha256" not in out and set(out) == {"$schema", "fixture", "catalog", "images", "cases"})
        check("tally: the facts handed back to the caller", set(got_facts) == {"s-img0.dd", "s-img1.dd"})
        import fixturelib as fl
        s = fl.Schemas()
        if s.available:
            real = json.loads(dest.read_text(encoding="utf-8"))   # the test's short IDs and slug, made real
            real.update(fixture="tfake-x-s", cases={f"T-{c}-001": e for c, e in real["cases"].items()})
            errs = s.errors(real, fl.schema_id("tally"))
            check("tally: the file validates against its schema", errs == [], errs)
        out2, _, _ = tally.tally_fixture("tfake", "s", aimed=["C"])
        check("tally: a rerun keeps proof and variant, drops a case no longer aimed at or found",
              out2["cases"]["A"].get("proof") == {"contains": ["x"]} and "D" not in out2["cases"], out2["cases"])
        check("aimed: the introduced case the rule did not find", tally.missing_aimed(out) == (["C"], ["D"]), tally.missing_aimed(out))
        # rematch: the rules change, the stored facts stay; the cases follow without the image
        (repo / "images" / "tfake" / "s.build.json").write_text(json.dumps({"log": [
            {"timestamp": "1", "on": "linux-host", "kind": "note", "text": "x", "cases_introduced": ["C"]}]}))
        rules.write_text("id\trule\tnote\nA\ttfake:sb.feature.jdev\t\nC\ttfake:sb.feature.main\t\n")
        stored = json.loads(dest.read_text(encoding="utf-8"))
        want = tally.recomputed_cases("tfake", "s", stored)
        check("rematch: the cases recomputed from the stored facts", {c: (e.get("file"), e.get("count")) for c, e in want.items()}
              == {"A": ("s-img1.dd", 1), "C": (None, 1)} and want["A"].get("proof") == {"contains": ["x"]}, want)
        for p in store.glob("tfake/*"):
            p.unlink()   # no image: rematch reads only the tally
        changed, _ = tally.rematch("tfake", "s")
        again, _ = tally.rematch("tfake", "s")
        check("rematch: rewrites the cases once, then nothing changes", changed and not again
              and json.loads(dest.read_text(encoding="utf-8"))["cases"] == want)
        stored["images"] = [{"file": "s-img0.vhdx", "role": "image", "objects": {"/cases/C/subject": {}, "/x": {}}}]
        stored["cases"] = {"C": {"at": "/x", "count": 1}}
        dest.write_text(json.dumps(stored), encoding="utf-8")
        argv, sys.argv = sys.argv, ["tally.py", "elsewhere", "s", "--fs", "tfake"]
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = [tally.main()]
            ok = repo / "catalog" / "tfake" / "rule-ok.tsv"
            ok.write_text("check\tid\treason\nelsewhere\tC\tthe form is the other object's\n")
            code.append(tally.main())
            ok.write_text("check\tid\treason\nelsewhere\tC\t\n")
            code.append(tally.main())
        sys.argv = argv
        check("elsewhere: named with its object, accepted with a reason, never without one",
              code == [1, 0, 2] and "(C at /x)" in said.getvalue(), (code, said.getvalue()))
        stored["images"][0]["objects"] = {"/x": {}}
        dest.write_text(json.dumps(stored), encoding="utf-8")
        ok.unlink()
        argv, sys.argv = sys.argv, ["tally.py", "elsewhere", "s", "--fs", "tfake"]
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = tally.main()
        sys.argv = argv
        check("elsewhere: nothing under /cases is said, never 0", code == 0 and "not checked" in said.getvalue() and "0 case" not in said.getvalue(), said.getvalue())
        man.write_text(json.dumps({"images": [{"file": "s-img1.dd", "role": "journal"}]}))
        try:
            tally.fixture_images("tfake", "s")
            check("images: no `image` file refused", False)
        except tally.Fatal:
            check("images: no `image` file refused", True)
        man.write_text(json.dumps({"images": [{"file": "s-img0.vhdx", "role": "image", "sha256": "<fill: written by observe>"}]}))
        (store / "tfake" / "s-img0.vhdx").write_text("x")
        (store / "tfake" / "s-img1.vhdx").write_text("x")
        fake.SIBLING_ROLES = ("journal",)
        check("images: the template's manifest is not read; the store's files with the SIBLING_ROLES instead",
              [(p.name, r) for p, r in tally.fixture_images("tfake", "s")] == [("s-img0.vhdx", "image"), ("s-img1.vhdx", "journal")])
        del fake.SIBLING_ROLES
        (store / "tfake" / "s-img0.vhdx").unlink()
        (store / "tfake" / "s-img1.vhdx").unlink()
        man.unlink()
        check("images: no manifest falls back to img0, a VHDX", [(p.name, r) for p, r in tally.fixture_images("tfake", "s")]
              == [("s-img0.vhdx", "image")])
        # a store VHDX is read through its raw disk: the caller's unpacked copy, the entry keeping the store's name
        (store / "tfake" / "s-img0.vhdx").write_text("not read")
        (tmp / "s-img0.dd").write_text("main")
        out3, _, f3 = tally.tally_fixture("tfake", "s", images=[(store / "tfake" / "s-img0.vhdx", "image")],
                                          raw={"s-img0.vhdx": tmp / "s-img0.dd"})
        check("tally: a VHDX read through the raw disk the caller gives, named as stored",
              [e["file"] for e in out3["images"]] == ["s-img0.vhdx"] and "tfake:sb.feature.main" in f3["s-img0.vhdx"]["volume"], out3)
        check("raw_disk: a raw file is read as it is", tally.raw_disk(tmp / "s-img0.dd", None, tmp) == tmp / "s-img0.dd")
        import shutil  # noqa: E402
        if shutil.which("qemu-img"):   # the unpack route itself: a sparse raw disk through a VHDX and back
            src = tmp / "d.dd"
            with open(src, "wb") as f:
                f.truncate(64 << 20)
                f.seek(5 << 20)
                f.write(b"data" * 1024)
            stored = fl.store_image(src, tmp / "d-img0.vhdx")
            back = tally.raw_disk(stored, None, tmp / "u")
            with open(stored, "rb") as f:
                sig = f.read(8)
            check("store_image/unpack_image: the disk comes back, sparse, the store file a VHDX",
                  sig == b"vhdxfile" and back.name == "d-img0.dd" and fl.same_content(src, back)
                  and fl.disk_bytes(stored) == 64 << 20 and os.stat(back).st_blocks * 512 < (1 << 20), back)
            with open(back, "r+b") as f:
                f.seek(40 << 20)
                f.write(b"\0")   # a zero written into a hole is the same content
            check("same_content: a written zero in a hole is the same bytes", fl.same_content(src, back))
            with open(back, "r+b") as f:
                f.seek(40 << 20)
                f.write(b"x")
            check("same_content: a changed byte in a hole differs", not fl.same_content(src, back))
    finally:
        tally.REPO, tally.plugin = saved_repo, saved_plugin
        os.environ.pop("CORPUS_IMAGE_STORE", None)

# ---- a case's path is the driver's: encrypted names map through the inode number -----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp)
    (repo / "images" / "tfake").mkdir(parents=True)
    saved_repo, tally.REPO = tally.REPO, repo
    try:
        objs = [{"path": "/d/\\xd8\\xa3tK", "ext4:inode.number": 14}, {"path": "/plain", "ext4:inode.number": 15}]
        check("renames: none without a view", tally.view_renames("tfake", "s", objs) == {})
        (repo / "images" / "tfake" / "s.manifest.json").write_text(json.dumps({"views": [{"file": "s.view.jsonl"}]}))
        (repo / "images" / "tfake" / "s.view.jsonl").write_text(
            json.dumps({"path": "/d/AbCdEf", "object": 14}) + "\n" + json.dumps({"path": "/plain", "object": 15}) + "\n")
        check("renames: the dump's ciphertext name becomes the view's name for the same inode; matching paths stay",
              tally.view_renames("tfake", "s", objs) == {"/d/\\xd8\\xa3tK": "/d/AbCdEf"}, tally.view_renames("tfake", "s", objs))
        # a view after a replay gives no names: the number may be another object's there, and what observe stored stays
        (repo / "catalog" / "ext4").mkdir(parents=True)
        (repo / "images" / "ext4").mkdir(parents=True)
        (repo / "catalog" / "ext4" / "case-rules.tsv").write_text("id\trule\tnote\nR\text4:x\t\nS\text4:y\t\n")
        (repo / "images" / "ext4" / "r.view.jsonl").write_text(json.dumps({"path": "/new", "object": 15}) + "\n" + json.dumps({"path": "/seen", "object": 14}) + "\n")
        facts = {"volume": {}, "objects": [{"path": "/raw", "ext4:inode.number": 14, "ext4:x": True}, {"path": "/old", "ext4:inode.number": 15, "ext4:y": True}]}
        stored = {"R": {"at": "/seen", "count": 1}, "S": {"at": "/old", "count": 1}}
        saved_plugin, tally.plugin = tally.plugin, lambda fs: types.SimpleNamespace(VOLUME_PREFIXES=("ext4:sb.",))
        try:
            got = {}
            for mount in (["ro", "noload"], ["ro"]):
                (repo / "images" / "ext4" / "r.manifest.json").write_text(json.dumps({"views": [{"file": "r.view.jsonl", "mount": mount}]}))
                got[mount[-1]] = {c: e["at"] for c, e in tally.compute_cases("ext4", "r", [("r-img0.vhdx", facts)], tally.load_rules("ext4"), [], old_cases=stored).items()}
            check("renames: from the view of the volume as it lies", got["noload"] == {"R": "/seen", "S": "/new"}, got)
            check("renames: a view after a replay gives no names, and a name only a view has stays", got["ro"] == {"R": "/seen", "S": "/old"}, got)
        finally:
            tally.plugin = saved_plugin
    finally:
        tally.REPO = saved_repo

# a block map whose map blocks repeat along their chain: the listing is cut at the repeated token
import io  # noqa: E402

ch = t4.MapChain()
check("chain: an IND of i_block[12] has no ancestors", ch.see("IND", 7) is None)
check("chain: a DIND after it starts its own chain", ch.see("DIND", 8) is None and ch.see("IND", 9) is None)
check("chain: an IND repeating its DIND repeats", ch.see("IND", 8) == {"level": "ind", "block": 8, "chain": [8]})
ch = t4.MapChain()
check("chain: a TIND naming itself as DIND repeats",
      ch.see("TIND", 2300) is None and ch.see("DIND", 2300) == {"level": "dind", "block": 2300, "chain": [2300]})
ch = t4.MapChain()
check("chain: the same block in two branches is no repeat", ch.see("TIND", 5) is None and ch.see("DIND", 6) is None
      and ch.see("IND", 7) is None and ch.see("DIND", 8) is None and ch.see("IND", 7) is None)


class Endless(io.RawIOBase):
    """A debugfs stdout whose BLOCKS listing of `stat <36>` never ends: (TIND):2300, (DIND):2300, (IND):2300, ..."""
    def __init__(self):
        self.head = b"debugfs: stat <35>\nBLOCKS:\n(0):10\nTOTAL: 1\n\ndebugfs: stat <36>\nBLOCKS:\n(0-11):20-31, (IND):40, " \
                    b"(12-1035):41-1064, (TIND):2300, "
        self.sent = 0

    def readable(self):
        return True

    def readinto(self, b):
        piece = self.head if self.sent == 0 else b"(DIND):2300, (IND):2300, " * 4000
        self.sent += 1
        if self.sent > 50:
            raise AssertionError("read past the repeat")
        n = min(len(b), len(piece))
        b[:n] = piece[:n]
        return n


outs, rep = [], {}
cut = t4.scan_debugfs(io.BufferedReader(Endless(), 1 << 12), outs, 0, rep)
text = b"".join(outs).decode()
check("scan: the endless listing is cut at the first repeat, in the second command",
      cut == 1 and rep == {1: {"level": "dind", "block": 2300, "chain": [2300]}}, (cut, rep))
check("scan: the cut listing ends with the repeated token and keeps what came before",
      text.endswith("(TIND):2300, (DIND):2300\n") and "debugfs: stat <35>" in text and "(IND):40" in text, text[-80:])
outs, rep = [], {}
check("scan: an output without a loop is copied whole",
      t4.scan_debugfs(io.BytesIO(b"debugfs: stat <12>\nBLOCKS:\n(0):5, (IND):6, (1-3):7-9\nTOTAL: 5\n"), outs, 0, rep) is None
      and rep == {} and b"".join(outs).endswith(b"TOTAL: 5\n"))

print(f"test_tally: {checks} checks, {failures} failed")
sys.exit(1 if failures else 0)

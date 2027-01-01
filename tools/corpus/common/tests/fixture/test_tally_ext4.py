#!/usr/bin/env python3
"""Tests for tally_ext4.py: its parsers and vocabulary, on text and records made here; nothing runs dumpe2fs or debugfs.
Run: python tools/corpus/common/tests/fixture/test_tally_ext4.py   (stdlib only; exit 1 on a failed expectation)"""
import io
import re
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import tally  # noqa: E402
if not (COMMON / "tally_ext4.py").is_file():
    sys.exit(print("SKIPPED: ext4's corpus is not checked out here (run it on corpus-ext4)"))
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
# A rule's atoms are split into volume and object atoms by name: the superblock, journal superblock, group, volume, journal and MMP
# structures are the volume's; the inode, extent, block map, symlink, xattr, ACL and directory structures are an object's.
volume_atoms = ["ext4:sb.feature.bigalloc", "ext4:sb.block_size", "ext4:jsb.feature.journal_64bit", "ext4:bg.flag.block_uninit",
                "ext4:bg.backup_sb", "ext4:vol.groups", "ext4:journal.commits", "ext4:mmp.sequence"]
object_atoms = ["ext4:inode.flag.extents", "ext4:inode.type", "ext4:extent.depth", "ext4:blockmap.ind", "ext4:symlink.kind",
                "ext4:xattr.ns.user", "ext4:acl.access", "ext4:dir.htree"]
check("volume and object atoms are told apart by the name under the scheme",
      all(tally.is_volume(n, P) for n in volume_atoms) and not any(tally.is_volume(n, P) for n in object_atoms),
      [n for n in volume_atoms if not tally.is_volume(n, P)] + [n for n in object_atoms if tally.is_volume(n, P)])

# ---- the vocabulary: one scheme, one source -----------------------------------------------------------------------------------------
names = [v[0] for v in t4.VOCABULARY]
check("vocabulary: every name is ext4:<structure>.<field>", all(re.match(r"^ext4:[a-z]+\.[a-z0-9_.]*$", n) for n in names), [n for n in names if not n.startswith("ext4:")])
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

# a block map whose map blocks repeat along their chain: the listing is cut at the repeated token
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

print(f"test_tally_ext4: {checks} checks, {failures} failed")
sys.exit(1 if failures else 0)

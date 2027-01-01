#!/usr/bin/env python3
"""Write the XFS fixture plan: catalog/xfs/fixture-plan.tsv (every valid case and the fixture that will hold it) and
fixture-plan.md (the fixtures, their settings, the totals, what is left out, the broken cases' images).

Usage (from the repository root): python .claude/skills/corpus-xfs/scripts/make-plan.py [--check] [--catalog DIR]
    --check: write nothing; exit 1 when a file differs from what would be written, and print the lines that differ
    --catalog DIR: read cases.jsonl there (another worktree's catalog/xfs); the rules and the plan stay this one's

A case that a design holds (its `shows`), or that a build record names in `cases_added`, has its home there. The home of any other comes from its rule in tally-rules.tsv, its area and how
it is built, not from its number: ROUTES below, first match wins; a case no route takes goes to the base. So the plan can be made again after cases are renumbered. A rule with alternatives has a
place for each form: the first one's is the home, the others are in `forms`. A `needs` names the other settings the case's variants
list, with the fixture that has each. Python 3.9+, standard library only.
"""
import argparse
import collections
import difflib
import json
import re
import sys
from pathlib import Path

CAT = Path("catalog/xfs")
BASE = "xfs-val-4k-default"

# slug: (format against the base, volume state, disk MiB, purpose)
FIXTURES = {
    BASE: ("(the defaults, every feature named)", "clean", 300, "What the mkfs.xfs 7.3.0 defaults and the driver make: files, extents, B-trees, attributes, ACLs, directories, links, special files, times, flags, shared extents"),
    "xfs-val-4k-plain-forms": ("-n parent=0", "clean", 300, "Plain forms without parent pointers: the largest attribute fork inside an inode, attribute and folder forks in many extents, gaps in a small folder, one file in several folders, a whiteout"),
    "xfs-val-4k-attr-dir": ("(defaults)", "clean", 300, "Attribute leaves and trees and large directories at their edges: full leaves, holes, equal hashes, remote values in pieces, B-tree forks of both kinds, node form of two levels, full and missing free blocks"),
    "xfs-val-4k-bmap": ("(defaults)", "clean", 300, "Fragmented files: B-trees of three levels, full leaves and roots, both forks as B-trees"),
    "xfs-val-ag-009": ("--unsupported -d agcount=4 -l size=4096b", "clean", 300, "Free space, inode, reverse map and refcount trees of two and more levels, uneven heights, full leaves"),
    "xfs-val-inobt-003": ("-d size=1000m,agsize=262144000", "clean", 1000, "A last AG shorter than the others, with free space, inodes and extents at its end"),
    "xfs-val-ag-001": ("grown with xfs_growfs by 64 to 4095 blocks", "clean", 304, "A last AG smaller than mkfs makes"),
    "xfs-val-ag-005": ("--unsupported -d agcount=1", "clean", 300, "One AG, no secondary superblock"),
    "xfs-val-1k-huge": ("-b size=1024 -d size=5t,agcount=10 (sparse)", "clean", 5 << 20, "Inode and block numbers above 32 bits whose low halves are those of other files; an entry with the number 0xffffffff"),
    "xfs-val-extent-003": ("-d size=20g,agcount=2 (sparse)", "clean", 20480, "An extent of the largest length, preallocated"),
    "xfs-val-4k-stripe": ("-d su=64k,sw=4", "clean", 600, "Stripe unit and width, the root inode's place behind them"),
    "xfs-val-super-012": ("-b size=65536 -s size=32768", "clean", 1024, "The largest sector size; needs a kernel with large block support (no 64 KiB pages)"),
    "xfs-val-super-011": ("-b size=65536; mount with usrquota", "clean", 1024, "64 KiB blocks: directory, attribute and remote value blocks"),
    "xfs-val-1k-blocks": ("-b size=1024 -s size=1024; mount with usrquota; -L of 12 bytes", "clean", 300, "1 KiB blocks with fragmented free space: free space trees of three levels, a bmbt of four, symlinks and remote values of several blocks and extents, seven dquots a block"),
    "xfs-val-dir-018": ("-n parent=0", "clean", 300, "A folder of 210000 names, whose hash index has two levels of nodes"),
    "xfs-val-log-066": ("then xfs_admin -U", "clean", 300, "A log that a tool formatted at cycle 2"),
    "xfs-val-4k-dirblk": ("-n size=8192", "clean", 300, "Directory blocks of two filesystem blocks in block, leaf and node form, one split over extents"),
    "xfs-val-super-013": ("-m crc=0 -i size=256", "clean", 300, "256-byte inodes (v4 only)"),
    "xfs-val-xattr-004": ("-i size=1024; one field edit", "clean (edited)", 300, "1024-byte inodes; an attribute of the largest name and value the short form takes"),
    "xfs-val-super-018": ("-m metadir=0,uquota,gquota,pquota", "clean", 300, "The quota inodes in the superblock, no metadata directory"),
    "xfs-val-inode-005": ("-m bigtime=0", "clean", 300, "Old timestamps on v3 inodes"),
    "xfs-val-4k-no-parent": ("-n parent=0", "clean", 300, "No parent pointers: symlinks and short forks with their whole room"),
    "xfs-val-4k-upgraded": ("made with bigtime=0,nrext64=0, then xfs_admin -O", "clean", 300, "Inodes of both forms beside each other after a feature was turned on"),
    "xfs-val-super-022": ("-m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 7.3", "clean", 300, "v5 without file types in directories"),
    "xfs-val-ag-003": ("-n parent=0; field edit", "clean (edited)", 300, "Orphans without a name on the unlinked lists; xfs_repair moves them to lost+found"),
    "xfs-val-log-062": ("-m metadir=1 -r rtdev=; xfs_growfs -R, then the cut", "dirty log", "300+96", "A grown realtime section that only the log knows"),
    "xfs-val-super-023": ("field edits of every superblock", "clean (edited)", 300, "v5 whose file type bit is the v4 one"),
    "xfs-val-super-008": ("xfs_admin -U after the format", "clean", 300, "A changed UUID: metadata keeps the old one in sb_meta_uuid"),
    "xfs-val-4k-label12": ("-L of 12 bytes, some above 0x7f; -i maxpct=0", "clean", 300, "A label that fills its field and is not ASCII, no limit on inode space"),
    # case-insensitive
    "xfs-val-4k-ci": ("-n version=ci", "clean", 300, "ASCII case-insensitive names on v5: block, leaf and node form, bytes above 0x7f, parent pointers"),
    # v4
    "xfs-val-4k-v4": ("-m crc=0 -l size=854b -n ftype=0 -i size=512", "clean", 300, "Version 4: every structure without checksums, v2 inodes, directory entries without a type"),
    "xfs-val-super-006": ("-m crc=0 -n ftype=1 -i align=1,projid32bit=0,attr=2 -l lazy-count=0 -d su=64k,sw=2 -s size=4096", "clean", 600, "Version 4 feature bits that are off in xfs-val-4k-v4"),
    "xfs-val-512-v4": ("-m crc=0 -b size=512; mount with usrquota", "clean", 300, "512-byte blocks: the smallest tree and attribute blocks, symlinks of two blocks"),
    "xfs-val-4k-v4-rt": ("-m crc=0 -r rtdev=,extsize=4096; field edit of a link's size", "clean (edited)", "300+64", "Version 4 with a realtime device: an extent tree of a realtime file, and links with bytes that a careless reader takes for more"),
    "xfs-val-super-005": ("-m crc=0 -s size=1024 -i attr=1", "clean", 300, "The fixed attribute fork offset"),
    "xfs-val-log-015": ("-m crc=0 -l version=1", "clean", 300, "Version 1 log records; no attribute, so the version bit stays clear"),
    "xfs-val-inode-015": ("-m crc=0; field edits", "clean (edited)", 300, "v4 inodes with v1 cores, DMAPI fields, flush counters"),
    "xfs-val-inode-001": ("-m crc=0 with xfsprogs 1.3.0, written by Linux 2.6.12", "clean", 300, "Version 1 inodes written by a driver of their time"),
    # quota
    "xfs-val-4k-quota": ("-m metadir=1; mounts with uquota,gquota,pquota", "clean", 300, "Dquots of the three types in the metadata directory: limits, timers, holes, large ids"),
    # realtime
    "xfs-val-realtime-002": ("-m metadir=0 -r rtdev=,extsize=4096", "clean", "300+64", "The realtime device without groups: bitmap and summary files without headers"),
    "xfs-val-realtime-001": ("-m metadir=0 -r rtdev=,extsize=28k, a size that is no multiple", "clean", "300+64", "Realtime extents of seven blocks, a tail that no extent uses"),
    "xfs-val-realtime-003": ("-m metadir=1 -r rtdev=,rgsize=8796093018112", "clean", "1500+64", "A realtime group size of 2^31-1 blocks: a bitmap of 259 MiB on the data device, which must leave every AG room"),
    "xfs-val-realtime-004": ("-m metadir=1 -r rtdev=; xfs_admin -U", "clean", "300+64", "The realtime superblock after a UUID change"),
    "xfs-val-zoned-001": ("-r zoned=1,rtdev= on an ordinary disk", "clean", "300+1280", "A zoned realtime device: groups as zones, no bitmap, used block counters, zone gaps off"),
    "xfs-val-zoned-002": ("-r rtdev= on a null_blk with zone capacity below its size, in the VM, then copied to an ordinary disk", "clean", "300+256", "Zones with a gap"),
    "xfs-val-4k-zoned-internal": ("-r zoned=1 on one device", "clean", 1600, "The realtime section behind the data section of one device; five groups"),
    # log geometry
    "xfs-val-log-001": ("-l logdev=,size=64m -r rtdev=", "clean", "300+64+64", "A log on its own device, beside a realtime device"),
    "xfs-val-log-002": ("-l su=256k", "clean", 300, "The largest log stripe unit"),
    "xfs-val-log-039": ("--unsupported -l size=2038m -d agcount=1 (sparse)", "clean", 4096, "The largest log (almost all zero)"),
    "xfs-val-log-007": ("a log written round once; the last mount's unmount record ends the ring", "clean", 300, "Head at the wrap point of a clean log full of older cycles"),
    "xfs-val-log-057": ("mkfs.xfs 3.2.4 -l su=64k", "clean", 300, "An unmount record longer than its h_size"),
    "xfs-val-log-005": ("$EDIT log-zero", "clean (edited)", 300, "A log of zeros"),
    "xfs-val-log-016": ("field edits of the clean log's unmount record", "clean (edited)", 300, "A header without a UUID and format"),
    # dirty logs from the driver
    "xfs-val-4k-dirty": ("fsync, then the VM is cut off", "dirty log", 300, "A small dirty log: buffers of the common types, inodes, inode creation"),
    "xfs-val-log-020": ("-n size=65536,parent=0", "dirty log", 300, "One checkpoint over several records with a folder block of 64 KiB in 257 regions"),
    "xfs-val-4k-dirty-many": ("many transactions, then the cut", "dirty log", 300, "Checkpoints over several records, relogged and cancelled buffers, large directories and attributes in the log"),
    "xfs-val-4k-dirty-wrapped": ("--unsupported -l size=2001b; many transactions, then the cut", "dirty log", 300, "A dirty log over the end of the ring, a record over the end"),
    "xfs-val-log-010": ("--unsupported -l size=2001b; the cut where the last record ends the ring", "dirty log", 300, "A dirty log whose first and last block carry one cycle"),
    "xfs-val-4k-dirty-256k": ("mount with logbsize=256k, large checkpoints", "dirty log", 300, "Records with extended headers, at the largest size"),
    "xfs-val-log-041": ("-n size=65536; mount with logbsize=16k; the cut after directory changes", "dirty log", 300, "A 64 KiB directory block as one region over more than two records"),
    "xfs-val-log-032": ("-m crc=0 -n ftype=0, written by Linux 3.10; mount with uquota; xfs_quota off, then the cut", "dirty log", 300, "Quotaoff items: no driver of today writes them"),
    "xfs-val-log-012": ("-l logdev=; the cut", "dirty log", "300+64", "A dirty log on its own device"),
    "xfs-val-log-055": ("xfs_admin -U, then the cut", "dirty log", 300, "Record headers with the new UUID, metadata with the old one; one checkpoint in one record"),
    "xfs-val-log-060": ("xfs_growfs, then the cut", "dirty log", 400, "A grown volume whose new AG count is in the log alone"),
    "xfs-val-realtime-007": ("-m metadir=0 -r rtdev=; the cut", "dirty log", "300+64", "Bitmap and summary buffers without headers"),
    "xfs-val-log-056": ("-m metadir=1,rmapbt=1,reflink=1 -r rtdev=; the cut", "dirty log", "300+64", "Realtime items and buffers with headers"),
    "xfs-val-log-037": ("a debugger break between an intent and its done item", "dirty log", 300, "Unfinished intents the driver left: extent free, reverse map, refcount, block map, attribute, exchange"),
    "xfs-val-4k-dirty-32bit": ("records in the 32-bit layout, $EDIT log-append", "dirty log (edited)", 300, "Items with the sizes of a 32-bit kernel"),
    # dirty logs made with log-append or an edit
    "xfs-val-4k-log-append": ("$EDIT log-append", "dirty log (edited)", 300, "One transaction with unusual ops: reserved bytes, ops of other transactions, odd flags"),
    "xfs-val-log-028": ("-m crc=0; $EDIT log-append", "dirty log (edited)", 300, "v2 inode items against the flush counter of the inode on the disk"),
    "xfs-val-4k-log-append-done": ("$EDIT log-append", "dirty log (edited)", 300, "Intents with their done item, a done item alone: recovery has nothing to finish"),
    "xfs-val-4k-log-append-maps": ("$EDIT log-append", "dirty log (edited)", 300, "Reverse map, refcount, block map and exchange intents that recovery finishes"),
    "xfs-val-4k-log-append-xattrs": ("sb LOG_XATTRS set, $EDIT log-append", "dirty log (edited)", 300, "Logged attribute operations"),
    "xfs-val-dir-028": ("--unsupported -m finobt=0,rmapbt=0,reflink=0 -n size=8192", "clean", 128, "A folder block in two extents that do not touch"),
    "xfs-val-log-088": ("$EDIT log-append", "dirty log (edited)", 300, "An unmount op between those of a transaction"),
    "xfs-val-log-022": ("$EDIT log-append", "dirty log (edited)", 300, "Buffer and inode items against a newer block on the disk, unknown types, reserved fields"),
    "xfs-val-log-061": ("$EDIT log-append", "dirty log (edited)", 300, "A buffer item against a newer block that carries another UUID"),
    "xfs-val-log-011": ("a dirty log with the last record damaged", "dirty log (edited)", 300, "A torn write at the head"),
    "xfs-val-log-059": ("a dirty log with the tail record damaged", "dirty log (edited)", 300, "An overwritten tail"),
    "xfs-val-log-058": ("a dirty wrapped log with a hole", "dirty log (edited)", 300, "A record that was never written between others"),
    "xfs-val-log-017": ("a dirty log with checksums over the other header size", "dirty log (edited)", 300, "The checksum an older 32-bit writer computed"),
    # field edits
    "xfs-val-log-003": ("field edits, several fields that do not overlap", "clean (edited)", 300, "Reserved and unused superblock and AG header fields, the LOG_XATTRS bit on a clean log"),
    "xfs-val-4k-edit-attr": ("field edits", "clean (edited)", 300, "Attribute forms no writer of today leaves"),
    "xfs-val-4k-edit-inode": ("field edits", "clean (edited)", 300, "Inode fields at their limits"),
}

# (slug, what must hold): `r` a pattern of the rule (its first alternative, `xfs:` left out), `t` one of the scenario, `a` the area,
# `e` True for a case only a field edit makes, `o` for one only a writer makes. The order counts.
D = r"log\.state=dirty"
ROUTES = [
    # plain forms that need a volume without parent pointers, or steps that the dense base disk does not have
    ("xfs-val-4k-plain-forms", dict(a="XATTR", t=r"^(shortform fork of the last total size that fits|Attr fork of one extent \(a single leaf block\) versus several)")),
    ("xfs-val-4k-plain-forms", dict(a="DIR", t=r"^(Shortform entry offsets: each stored offset|directory data fork in extents format against btree|several names \(hard links\) for one inode with the same ftype in different)")),
    ("xfs-val-4k-plain-forms", dict(a="SPECIAL", t=r"^RENAME_WHITEOUT leaves")),
    ("xfs-val-log-020", dict(a="LOG", t=r"^a checkpoint with many items over many records and a buffer item")),
    ("xfs-val-512-v4", dict(r=r"xattr\.form=node & xattr\.(levels>=2|node_full)")),
    ("xfs-val-log-056", dict(r=r"log\.buf\.type\.sb>0$", t=r"^superblock buffer item")),
    ("xfs-val-realtime-001", dict(r=r"data\.unwritten & data\.hole_middle.*!sb\.incompat\.metadir", a="REALTIME")), ("xfs-val-realtime-002", dict(r=r"!sb\.incompat\.metadir", a="REALTIME")),
    ("xfs-val-super-005", dict(r=r"!xfs:sb\.features2_bit\.lazysbcount")),
    ("xfs-val-super-022", dict(r=r"version=5 & .*dir\.no_ftype")),
    ("xfs-val-ag-003", dict(r=r"agi\.unlinked_(chain_max|buckets)", a="AG", e=True)),
    ("xfs-val-log-062", dict(r=r"sb_raises_rgcount")), ("xfs-val-log-056", dict(r=r"dbroot_rtrmap")),
    ("xfs-val-4k-label12", dict(r=r"label_bytes=12")), ("xfs-val-4k-bmap", dict(r=r"data\.levels=3")),
    ("xfs-val-ag-009", dict(r=r"bno_level_max=2")), ("xfs-val-4k-edit-inode", dict(r=r"nlink=214748364")),
    # what no one dirty log holds with the rest: one record, a transaction cut in half, the old widths and types
    ("xfs-val-1k-huge", dict(r=r"inumber_ffffffff")),
    ("xfs-val-dir-028", dict(r=r"dirblk_split")),
    ("xfs-val-log-088", dict(r=r"op\.unmount_inside")),
    ("xfs-val-log-055", dict(r=D + r".*one_record")), ("xfs-val-4k-log-append", dict(r=D + r".*tx\.uncommitted")),
    ("xfs-val-4k-stripe", dict(r=r"rootino_first & sb\.unit>0")),
    ("xfs-val-super-018", dict(r=r"rootino_first & inode\.role=rbitmap")), ("xfs-val-4k-no-parent", dict(r=r"!sb\.incompat\.parent")),
    ("xfs-val-zoned-001", dict(r=r"rtreserved=0")),
    # past writers
    ("xfs-val-inode-001", dict(r=r"(inode\.version=1|!sb\.versionnum_bit\.morebits)$", e=False)),
    ("xfs-val-log-057", dict(r=r"len_above_size")),
    ("xfs-val-log-056", dict(r=r"rt\.refcount\.cow")),
    (BASE, dict(r=r"(features_log_incompat=0|rt\.device=none)")), ("xfs-val-4k-dirty", dict(r=D + r".*!log\.wrapped")),
    ("xfs-val-super-023", dict(r=r"!sb\.incompat\.ftype & sb\.features2_bit\.ftype")),
    ("xfs-val-4k-no-parent", dict(r=r"dir\.name_max=255 & dir\.name_min=1")),
    ("xfs-val-4k-attr-dir", dict(r=r"xattr\.local_name_255")), ("xfs-val-4k-log-append", dict(r=r"ops_mismatch")), ("xfs-val-4k-edit-attr", dict(r=r"acl\.perm_high")), ("xfs-val-xattr-004", dict(r=r"xattr\.max_entry")), ("xfs-val-extent-003", dict(r=r"max_blocks=2097151")),
    # dirty logs: made by hand
    ("xfs-val-log-017", dict(r=r"crc_other_size")), ("xfs-val-log-059", dict(r=r"tail_crc_bad")), ("xfs-val-log-011", dict(r=r"torn_crc")),
    ("xfs-val-log-058", dict(r=r"log\.hole")), ("xfs-val-4k-dirty-32bit", dict(r=r"layout32")),
    ("xfs-val-4k-log-append-xattrs", dict(r=D + r".*(attri|xattrs)")),
    ("xfs-val-log-056", dict(r=D + r".*(efi_rt|realtime|metadir & log\.buf\.type\.rt|xmi>0 & sb\.rblocks)")),
    ("xfs-val-1k-huge", dict(r=r"inumber_ffffffff")),
    ("xfs-val-log-088", dict(r=r"op\.unmount_inside")),
    ("xfs-val-log-055", dict(r=D + r".*meta_uuid")),
    ("xfs-val-log-037", dict(r=D + r".*(log\.open|item\.(efi|bui))", o=True)),
    ("xfs-val-4k-log-append-done", dict(r=D + r".*(log\.(done|orphan_done)\.|efi\.split)")), ("xfs-val-log-032", dict(r=D + r".*item\.quotaoff>0$")),
    ("xfs-val-4k-log-append-maps", dict(r=D + r".*(log\.(open|rui|cui|bui|xmi)\.|item\.(rui|cui|bui|xmi))")),
    ("xfs-val-log-028", dict(r=D + r".*version=4 & log\.inode\.flushiter")),
    ("xfs-val-log-061", dict(r=D + r".*buf\.other_uuid")), ("xfs-val-log-022", dict(r=D + r".*(log\.(buf|inode)\.|orphan)", e=True)), ("xfs-val-log-022", dict(r=D + r".*(disk_newer|aowner|downer)")),
    ("xfs-val-log-010", dict(r=D + r".*same_cycle")), ("xfs-val-4k-dirty-wrapped", dict(r=D + r".*(wrap|stale)")),
    ("xfs-val-4k-log-append", dict(r=D + r".*log\.(op|tx|rec)\b", e=True)),
    # dirty logs: the driver's, cut off
    ("xfs-val-log-012", dict(r=D + r".*external")),
    ("xfs-val-realtime-007", dict(r=D + r".*(type\.rtbitmap|type\.rtsummary)")),
    ("xfs-val-4k-dirty-256k", dict(r=D + r".*(len_max>32768|=262144)")), ("xfs-val-4k-dirty", dict(r=D + r".*len_min<=32768")),
    ("xfs-val-log-041", dict(r=D + r".*middle_piece")),
    ("xfs-val-4k-dirty-many", dict(r=D + r".*(cancel|relogged|records_max|split|dir_|da_node|attr_leaf|dbroot|committed>=|runs_max|partial|interleaved|mixed|icreate\.count_min)")),
    ("xfs-val-4k-dirty", dict(r=D)),
    ("xfs-val-log-060", dict(a="LOG", t=r"growfs")), ("xfs-val-log-056", dict(a="LOG", t=r"(rtgroups|realtime)")),
    ("xfs-val-4k-dirty-many", dict(a="LOG", t=r"cancel table")),
    # log geometry and clean logs
    ("xfs-val-log-005", dict(r=r"log\.state=zeroed")), ("xfs-val-log-001", dict(r=r"log\.external")),
    ("xfs-val-log-016", dict(r=r"fs_uuid_null")),
    ("xfs-val-log-039", dict(r=r"log\.blocks=4173824")), ("xfs-val-log-002", dict(r=r"logsunit=262144")),
    ("xfs-val-log-007", dict(r=r"ends_at_log_end")), ("xfs-val-log-007", dict(r=r"long_stale_cycles")),
    ("xfs-val-log-015", dict(r=r"!sb\.versionnum_bit\.(logv2|attr)\b")),
    ("xfs-val-4k-v4", dict(r=r"version=4 & log\.rec")),
    # zoned and realtime
    ("xfs-val-zoned-002", dict(r=r"zone_gaps$")), ("xfs-val-4k-zoned-internal", dict(r=r"zoned & (sb\.rtstart>0|rt\.device=internal|sb\.rgcount=5)")),
    ("xfs-val-zoned-001", dict(r=r"zoned")), ("xfs-val-zoned-001", dict(a="ZONED")),
    ("xfs-val-realtime-003", dict(r=r"rgextents=2147483647")), ("xfs-val-realtime-004", dict(r=r"rt\.sb.*meta_uuid$")),
    ("xfs-val-realtime-001", dict(r=r"(!sb\.rextsize_power|rt_tail|rblocks>0 & sb\.rextsize>1)")),
    ("xfs-val-realtime-002", dict(r=r"(rblocks>0|!rt\.(bitmap|summary)_header|newrtbm|rt\.device=external$)", a="REALTIME")), ("xfs-val-realtime-002", dict(r=r"newrtbm")),
    ("xfs-val-1k-blocks", dict(r=r"quota\.per_block=7 ")),
    ("xfs-val-4k-quota", dict(r=r"(quota\.(user|group|project|metadir)|metatype=(usr|grp|prj)quota)")), ("xfs-val-4k-quota", dict(a="SUPER", r=r"^-$")),
    # v4 and past features
    ("xfs-val-inode-015", dict(r=r"(inode\.version=1|dmevmask|flushiter)")),
    ("xfs-val-512-v4", dict(r=r"blocksize=512")), ("xfs-val-4k-ci", dict(r=r"borg")),
    ("xfs-val-super-005", dict(r=r"!sb\.features2_bit\.attr2")), ("xfs-val-super-013", dict(r=r"inodesize=256")),
    ("xfs-val-super-006", dict(r=r"version=4.*(dalign|bit\.sector|!sb\.features2_bit\.projid32|features2_bit\.ftype)")),
    ("xfs-val-4k-v4", dict(r=r"(version=4|dir\.no_ftype)")), ("xfs-val-4k-v4", dict(a="ACL", r=r"version=4")),
    # features off, other geometries
    ("xfs-val-super-018", dict(r=r"!sb\.incompat\.metadir")),
    ("xfs-val-4k-upgraded", dict(a="INODE", r=r"incompat\.(bigtime|nrext64)")),
    ("xfs-val-inode-005", dict(r=r"!inode\.flag2\.bigtime")), ("xfs-val-4k-no-parent", dict(r=r"(symlink\.room=0|symlink\.small_remote|data\.full & inode\.forkoff=0|inode\.forkoff=0|xattr\.form=none)")),
    ("xfs-val-4k-no-parent", dict(r=r"symlink\.form=local & inode\.forkoff>0")),
    ("xfs-val-super-008", dict(r=r"incompat\.meta_uuid")), ("xfs-val-4k-label12", dict(r=r"label_not_ascii")),
    ("xfs-val-4k-label12", dict(r=r"(label_bytes=0|imax_pct=0)")), ("xfs-val-ag-005", dict(r=r"agcount=1$")),
    ("xfs-val-ag-001", dict(r=r"last_ag_blocks<")), ("xfs-val-inobt-003", dict(r=r"(last_ag_short|short_last_ag|last_of_ag)")),
    ("xfs-val-1k-huge", dict(r=r"(i8count>0|inumber_high|parent_high|startblock_max>=)", e=False)), ("xfs-val-4k-stripe", dict(r=r"dalign")),
    ("xfs-val-super-012", dict(r=r"sectsize=32768")),
    ("xfs-val-super-011", dict(r=r"blocksize=65536")), ("xfs-val-1k-blocks", dict(r=r"symlink\.extents=2")), ("xfs-val-1k-blocks", dict(r=r"blocksize=1024")),
    ("xfs-val-4k-dirblk", dict(r=r"dir(\.dirblk|blk_split|blklog>)")),
    ("xfs-val-xattr-004", dict(r=r"inodesize=1024")),
    # field edits
    ("xfs-val-log-003", dict(r=r"(log_incompat|features_log_incompat>0)")),
    ("xfs-val-log-003", dict(r=r"^(sb|agf|agi)\.", e=True)), ("xfs-val-4k-edit-attr", dict(a="XATTR", e=True)), ("xfs-val-4k-edit-attr", dict(a="ACL", e=True)),
    ("xfs-val-4k-edit-inode", dict(e=True)),
    ("xfs-val-4k-edit-attr", dict(r=r"(xattr\.incomplete|acl\.entries=0|xattr\.totsize=4|spare_nonzero)")), ("xfs-val-4k-edit-attr", dict(a="ACL", r=r"^-$", t=r"nonzero")),
    ("xfs-val-4k-edit-inode", dict(r=r"(nlink>65535|inode\.type=fifo & inode\.nlink)")),
    # shapes that need many blocks
    ("xfs-val-4k-attr-dir", dict(r=r"(leaf_full|node_full|levels>=2|dup_run_split|pieces_max|aformat=btree|anextents=32767|free_regions_many|pptr\.form=node|xattr\.hash_dups)", a="XATTR")),
    ("xfs-val-4k-attr-dir", dict(r=r"(node_levels>=2|leaf_blocks=1|dup_run_split|free_full|free_hole|node_root_full|dir\.hole|empty_block|dir\.leaf_full|hash_dups|block_full)")),
    ("xfs-val-4k-bmap", dict(r=r"(data\.(levels>=3|root_full|max_blocks)|aformat=btree)")), ("xfs-val-4k-bmap", dict(a="EXTENT", r=r"^-$")),
    ("xfs-val-ag-009", dict(r=r"(levels_max>=2|btreeblks_max|levels_differ|(rmapbt|refcountbt)\.leaf_full|to_ag_end|attr_bmbt)")), ("xfs-val-ag-009", dict(a="AG", r=r"^-$")),
]

# (area pattern, scenario pattern, reason): cases with no home
LEFT_OUT = [
]
AREAS_NOTE = "no case needs Windows, macOS, DOS or NetBSD as its writer; IRIX forms are made by field edits"

FIXED = {}   # (planned image, case): the `-fixed` image that holds it
def load(catalog):
    cases = [json.loads(x) for x in (catalog / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    cases = [c for c in cases if c["class"] == "VAL"]   # a broken case has an image of its own (break_section)
    rules = {}
    for line in (CAT / "tally-rules.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        cid, rule, _ = (line + "\t").split("\t")[:3]
        rules[cid] = rule
    return cases, rules


def route(case, form):
    """(slug, method) of one form, an alternative of the case's rule."""
    first = form.replace("xfs:", "").replace(" & !inode.internal", "")
    area, text = case["area"], case.get("scenario", "")
    build = case.get("build", [])
    by = {b["by"] for b in build}
    edit = "field-edit" in by and "writer" not in by
    for slug, w in ROUTES:
        if ("r" not in w or re.search(w["r"], first)) and ("t" not in w or re.search(w["t"], text)) and \
                ("a" not in w or re.fullmatch(w["a"], area)) and ("e" not in w or w["e"] == edit) and ("o" not in w or "field-edit" not in by):
            return slug, "field-edit" if edit else "writer"
    return BASE, "field-edit" if edit else "writer"


FACTS = {}    # slug: the stored facts of its image (its tally); empty in a checkout without tallies
OLD = {}      # id: the committed plan's `forms`, kept where there are no tallies


def load_facts():
    sys.path.insert(0, str(Path("tools") / "corpus" / "common"))
    import tally
    for p in sorted(Path("images/xfs").glob("*.tally.json")):
        if "-val-" in p.name:
            FACTS[p.name[:-len(".tally.json")]] = [f for _, f in tally.stored_walk(json.loads(p.read_text(encoding="utf-8"))) if f]
    for line in (CAT / "fixture-plan.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        OLD[line.split("\t")[0]] = line.split("\t")[2]
    return tally


def holders(form):
    """The images whose stored facts hold one form of a rule."""
    alts = TALLY.parse(form)
    return [s for s, images in FACTS.items() if any(TALLY.evaluate_all(alts, f, TALLY.plugin("xfs").VOLUME_PREFIXES) for f in images)]


def forms(case, rule, home):
    """The other alternatives of the rule that `home` does not hold: `form: slug`, an image whose facts hold it (the planned one, when that
    does), or the reason why there is none."""
    if not FACTS:
        return OLD.get(case["id"], "-")
    out = []
    for form in rule.split(" | ")[1:]:
        at = holders(form)
        if home in at:
            continue
        slug = next((s for pattern, s in FORM_ROUTES if re.search(pattern, form)), None) or route(case, form)[0]
        if slug not in at:
            slug = at[0] if at else slug if slug.startswith("none planned") else "no image"
        out.append(form.replace("xfs:", "").replace(" & !inode.internal", "") + ": " + slug)
    return "; ".join(out) or "-"


FORM_ROUTES = [   # places of one form, before ROUTES: (pattern of the alternative, slug)
    (r"blocksize=512\b", "xfs-val-512-v4"), (r"blocksize=65536", "xfs-val-super-011"), (r"blocksize=1024", "xfs-val-1k-blocks"),
    (r"log\.blocks=2097152", "none planned (a 1 GiB log for one number)"),
    (r"data\.levels=4|bno_level_max=3|agfl\.slots=247", "xfs-val-1k-blocks"), (r"agfl\.slots=1024", "xfs-val-super-006"), (r"agfl\.slots=256", "xfs-val-super-005"),
    (r"fl_wrapped", "xfs-val-ag-009"), (r"fl_full", "none planned (only an edit fills the list)"), (r"acl\.pad_nonzero", "xfs-val-4k-edit-attr"), (r"root_records=2", "xfs-val-4k-bmap"),
    (r"imax_pct=100", "none planned (the largest percentage: only a writer reads it)"), (r"dirblklog=4", "none planned (the size alone: 8 KiB folder blocks show the same)"),
    (r"label_bytes<12", BASE), (r"!sb\.versionnum_bit\.attr\b", "xfs-val-log-015"), (r"rt\.rmap\.levels_max>=3", "none planned (a third level, by size alone)"),
    (r"form=short & xfs:inode\.version=2", "xfs-val-4k-v4"), (r"uid=4294967295|setid & xfs:inode\.type=symlink", "xfs-val-4k-edit-inode"), (r"inode\.number>4294967295", "xfs-val-1k-huge"),
    (r"field\.abroot", "xfs-val-4k-dirty-many"), (r"item\.(rui|cui)_rt", "xfs-val-log-056"),
]


# a variant's value: the fixture that has it, for a case whose home is another
OTHER = {"crc=0": "xfs-val-4k-v4", "size=512": "xfs-val-512-v4", "size=1024": "xfs-val-1k-blocks", "size=65536": "xfs-val-super-011",
         "finobt=0": "xfs-val-dir-028", "rmapbt=0": "xfs-val-xattr-023",
         "bigtime=0": "xfs-val-inode-005", "attr=1": "xfs-val-super-005", "metadir=0": "xfs-val-super-018",
         "parent=0": "xfs-val-4k-no-parent", "version=1": "xfs-val-log-015", "version=ci": "xfs-val-4k-ci"}


# forms on which nothing differs for a reader: no design names them, the tally of this image holds them
HELD_BY = {
}


def needs(case, home):
    out = []
    for v in case.get("variants") or []:
        if v.get("setting") in (None, "None", "mkfs.xfs:-s"):
            continue
        for value in v.get("values") or []:
            other = OTHER.get(str(value))
            if v["setting"] == "mkfs.xfs:-i" and str(value).startswith("size="):
                other = {"size=256": "xfs-val-super-013", "size=1024": "xfs-val-xattr-004"}.get(value)
            if v["setting"] == "mkfs.xfs:-n" and str(value).startswith("size="):
                other = "xfs-val-4k-dirblk"
            if other and other != home and not (value == "crc=0" and "v4" in home):
                out.append(f"{value}: {other}")
    return "; ".join(dict.fromkeys(out)) or "-"


def make(catalog):
    cases, rules = load(catalog)
    rows, out, homes = [], [], collections.defaultdict(list)
    for p in sorted((CAT / "designs").glob("*-fixed.json")):   # written beside a planned image whose other cases xfs_repair passes
        d = json.loads(p.read_text(encoding="utf-8"))
        of = p.stem[:-len("-fixed")]
        FIXTURES[p.stem] = (*(FIXTURES.get(of) or ('-m crc=0; field edit', 'clean (edited)', 300))[:3], f"The forms of `{of}` that xfs_repair changes")
        FIXED.update({(of, c): p.stem for s in d["steps"] for c in s.get("case") or []})
    held = collections.defaultdict(list)
    for p in sorted((CAT / "designs").glob("*.json")):
        if "-val-" in p.stem:
            d = json.loads(p.read_text(encoding="utf-8"))
            FIXTURES.setdefault(p.stem, ("see its design", "see its design", str(d["configuration"].get("size", "-")).replace("M", ""), d["purpose"]))
            for c in d.get("shows") or {}:
                held[c].append(p.stem)
    for p in sorted(Path("images/xfs").glob("*-val-*.build.json")):   # recorded after the build: the disk already holds the form
        for c in json.loads(p.read_text(encoding="utf-8")).get("cases_added") or []:
            held[c].append(p.name[:-len(".build.json")])
    for c in sorted(cases, key=lambda c: c["id"]):
        area = c["area"]
        why = next((r for a, t, r in LEFT_OUT if re.fullmatch(a, area) and re.search(t, c.get("scenario", ""))), None)
        rule = rules.get(c["id"], "-")
        if why:
            out.append((c["id"], why))
            rows.append((c["id"], "-", "-", "-", "-", "left out: " + why))
            continue
        home, method = route(c, rule.split(" | ")[0])
        routed, home = home, FIXED.get((home, c["id"]), home)
        if held.get(c["id"]) and home not in held[c["id"]]:
            routed = home = held[c["id"]][0]
        elif c["id"] in HELD_BY:
            routed = home = HELD_BY[c["id"]]
        homes[home].append(c["id"])
        rows.append((c["id"], home, forms(c, rule, routed), needs(c, routed), method, "no tally rule: checked by hand" if rule == "-" else ""))
    tsv = "id\thome\tforms\tneeds\tmethod\tnote\n" + "".join("\t".join(r) + "\n" for r in rows)
    planned = [s for s in FIXTURES if homes.get(s)]
    second = {s for r in rows for s in re.findall(r"xfs-[\w-]+", r[2] + " " + r[3])}
    only_second = [s for s in FIXTURES if s in second and s not in planned]
    unused = [s for s in FIXTURES if s not in planned and s not in second]
    if set(homes) - set(FIXTURES):
        sys.exit(f"make-plan: routes to unknown fixtures: {sorted(set(homes) - set(FIXTURES))}")
    placed = sum(len(v) for v in homes.values())
    single = sum(1 for v in homes.values() if len(v) == 1)
    md = [f"""# XFS fixture plan: every case and the fixture that will hold it

Written by `.claude/skills/corpus-xfs/scripts/make-plan.py` from `cases.jsonl` and `tally-rules.tsv`; run it again after either changes,
and change a placement in its `ROUTES`. Each valid case has one home in [fixture-plan.tsv](fixture-plan.tsv) (`id`, `home`, `forms`: the
other forms of its rule and the fixture that holds each, `needs`: the other settings of its variants and the fixture that has each, `method`, `note`). The designs say
how each image is made.

## Totals

- **{len(planned) + len(only_second)} fixtures**: the base and {len(planned) + len(only_second) - 1} others; {single} hold a single case.
- **{placed} cases placed**, **{len(out)} left out**, {placed + len(out)} in all. The base holds {len(homes[BASE])}.
- A volume-wide value (the version, a feature, a size, a log state) is one per image, so it makes a fixture of its own; field edits
  share an image within one area where the fields do not overlap.

The base command is the format of `designs/{BASE}.json`: every feature mkfs.xfs 7.3.0 turns on by default, named. Each fixture below
adds its options to it or replaces the values it names (`crc=0` takes every v5 feature away). Sizes are the disk's, in MiB, data and
other device; the images are sparse.

## Fixtures

| Slug | Format (against the base) | Volume state | Disk (MiB) | Cases | Purpose |
|---|---|---|---|---|---|"""]
    for s in planned + only_second:
        f = FIXTURES[s]
        md.append(f"| `{s}` | {f[0]} | {f[1]} | {f[2]} | {len(homes.get(s, []))} | {f[3]} |")
    md.append("\n## Left out\n")
    md += [f"- {i}: {why}." for i, why in out]
    md.append(f"- By writer: {AREAS_NOTE}.")
    md.append("\n## Cases by fixture\n")
    md += [f"- `{s}`: {', '.join(x[4:] for x in homes[s])}" for s in planned]
    return tsv, "\n".join(md) + "\n", (len(planned) + len(only_second), placed, len(out), unused, homes)


def break_section(catalog):
    """The images of the broken cases, one each: how they are made, and the numbers by area."""
    broken = [r for r in (json.loads(x) for x in (catalog / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()) if r["class"] != "VAL"]
    files = {r["id"] for r in broken if (catalog / "designs" / f"{r['id'].lower()}.json").is_file()}
    out = ["", "## Broken cases", "",
           f"One case, one image: `designs/<case in lower case>.json`. {len(broken)} cases, {len(files)} with a design.", "",
           "- **No image holds two broken cases.** `xfs_repair` gives one verdict for a volume, and a mount one refusal or shutdown: with two, one that",
           "  nobody notices would pass for noticed.",
           "- **Small bases**: the volume and its log as small as the form allows (`size=64m`, `-l size=9m`).", "",
           "| Area | Cases | Designs |", "|---|---|---|"]
    for area in sorted({r["area"] for r in broken}):
        ids = [r["id"] for r in broken if r["area"] == area]
        out.append(f"| {area} | {len(ids)} | {sum(i in files for i in ids)} |")
    return "\n".join(out) + "\n"


def main():
    global TALLY
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--catalog", type=Path, default=CAT)
    a = ap.parse_args()
    TALLY = load_facts()
    tsv, md, (n, placed, out, unused, homes) = make(a.catalog)
    files = {CAT / "fixture-plan.tsv": tsv, CAT / "fixture-plan.md": md + break_section(a.catalog)}
    if a.check:
        old = [str(p) for p, t in files.items() if not p.is_file() or p.read_text(encoding="utf-8") != t]
        for p in old:
            had = Path(p).read_text(encoding="utf-8").splitlines() if Path(p).is_file() else []
            for line in difflib.unified_diff(had, files[Path(p)].splitlines(), n=0, lineterm=""):
                if line[:1] in "+-" and line[:3] not in ("+++", "---"):
                    print(f"{p}: {line[:200]}")
        print("make-plan: up to date" if not old else f"make-plan: out of date: {', '.join(old)}")
        return 1 if old else 0
    for p, t in files.items():
        p.write_text(t, encoding="utf-8", newline="\n")
    print(f"make-plan: {n} fixtures, {placed} cases placed, {out} left out" + (f"; fixtures without a case: {', '.join(unused)}" if unused else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Write the XFS fixture plan: catalog/xfs/fixture-plan.tsv (every active case and the fixture that will hold it) and
fixture-plan.md (the fixtures, their settings, the totals, what is left out).

Usage (from the repository root): python .claude/skills/corpus-xfs/scripts/make-plan.py [--check] [--catalog DIR]
    --check: write nothing; exit 1 when a file differs from what would be written
    --catalog DIR: read cases.jsonl there (another worktree's catalog/xfs); the rules and the plan stay this one's

A case that a design holds (its `shows`) has its home there. The home of any other comes from its rule in case-rules.tsv, its area and how
it is built, not from its number: ROUTES below, first match wins; a case no route takes goes to the base. So the plan can be made again after cases are renumbered. A rule with alternatives has a
place for each form: the first one's is the home, the others are in `forms`. A `needs` names the other settings the case's variants
list, with the fixture that has each. Python 3.9+, standard library only.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

CAT = Path("catalog/xfs")
BASE = "xfs-4k-default"

# slug: (format against the base, volume state, disk MiB, purpose)
FIXTURES = {
    BASE: ("(the defaults, every feature named)", "clean", 300, "What the mkfs.xfs 7.3.0 defaults and the driver make: files, extents, B-trees, attributes, ACLs, directories, links, special files, times, flags, shared extents"),
    "xfs-4k-plain-forms": ("-n parent=0", "clean", 300, "Plain forms without parent pointers: the largest attribute fork inside an inode, attribute and folder forks in many extents, gaps in a small folder, one file in several folders, a whiteout"),
    "xfs-4k-attr-dir": ("(defaults)", "clean", 300, "Attribute leaves and trees and large directories at their edges: full leaves, holes, equal hashes, remote values in pieces, B-tree forks of both kinds, node form of two levels, full and missing free blocks"),
    "xfs-4k-bmap": ("(defaults)", "clean", 300, "Fragmented files: B-trees of three levels, full leaves and roots, both forks as B-trees"),
    "xfs-4k-trees": ("--unsupported -d agcount=4 -l size=4096b", "clean", 300, "Free space, inode, reverse map and refcount trees of two and more levels, uneven heights, full leaves"),
    "xfs-4k-full-ag": ("(defaults)", "clean", 300, "An AG with no free block, all inodes used (an empty free inode tree)"),
    "xfs-4k-short-ag": ("-d size=1000m,agsize=262144000", "clean", 1000, "A last AG shorter than the others, with free space, inodes and extents at its end"),
    "xfs-4k-short-ag-grown": ("grown with xfs_growfs by 64 to 4095 blocks", "clean", 304, "A last AG smaller than mkfs makes"),
    "xfs-4k-single-ag": ("--unsupported -d agcount=1", "clean", 300, "One AG, no secondary superblock"),
    "xfs-4k-many-ags": ("--unsupported -l size=2001b -d agsize=16m, 1000 AGs and more", "clean", 16384, "Thousands of AGs of the smallest size (sparse)"),
    "xfs-1k-huge": ("-b size=1024 -d size=5t,agcount=10 (sparse)", "clean", 5 << 20, "Inode and block numbers above 32 bits whose low halves are those of other files; an entry with the number 0xffffffff"),
    "xfs-1k-huge-edit": ("as xfs-1k-huge; field edit", "clean (edited)", 5 << 20, "A top byte in the eight-byte inode number of an entry"),
    "xfs-4k-long-extent": ("-d size=20g,agcount=2 (sparse)", "clean", 20480, "An extent of the largest length, preallocated"),
    "xfs-4k-odd-ag": ("-d agsize=19201b", "clean", 301, "An AG size that is no power of two"),
    "xfs-4k-growfs": ("grown with xfs_growfs -d", "clean", 400, "Secondary superblocks older than the primary"),
    "xfs-4k-stripe": ("-d su=64k,sw=4", "clean", 600, "Stripe unit and width, the root inode's place behind them"),
    "xfs-4k-sector4k": ("-s size=4096", "clean", 300, "4096-byte sectors: AG headers, AGFL slots, log records padded to the sector"),
    "xfs-64k-sector32k": ("-b size=65536 -s size=32768", "clean", 1024, "The largest sector size; needs a kernel with large block support (no 64 KiB pages)"),
    "xfs-64k-blocks": ("-b size=65536; mount with usrquota", "clean", 1024, "64 KiB blocks: directory, attribute and remote value blocks"),
    "xfs-1k-blocks": ("-b size=1024 -s size=1024; mount with usrquota; -L of 12 bytes", "clean", 300, "1 KiB blocks with fragmented free space: free space trees of three levels, a bmbt of four, symlinks and remote values of several blocks and extents, seven dquots a block"),
    "xfs-4k-dirblk": ("-n size=8192", "clean", 300, "Directory blocks of two filesystem blocks in block, leaf and node form, one split over extents"),
    "xfs-4k-inode256-v4": ("-m crc=0 -i size=256", "clean", 300, "256-byte inodes (v4 only)"),
    "xfs-4k-inode1k": ("-i size=1024; one field edit", "clean (edited)", 300, "1024-byte inodes; an attribute of the largest name and value the short form takes"),
    "xfs-4k-inode2k": ("-i size=2048", "clean", 300, "2048-byte inodes: a large short attribute fork and short directory"),
    "xfs-4k-no-metadir": ("-m metadir=0,uquota,gquota,pquota", "clean", 300, "The quota inodes in the superblock, no metadata directory"),
    "xfs-4k-no-reflink": ("-m reflink=0", "clean", 300, "No refcount tree"),
    "xfs-4k-no-nrext64": ("-i nrext64=0", "clean", 300, "Small extent counters"),
    "xfs-4k-no-bigtime": ("-m bigtime=0", "clean", 300, "Old timestamps on v3 inodes"),
    "xfs-4k-no-parent": ("-n parent=0", "clean", 300, "No parent pointers: symlinks and short forks with their whole room"),
    "xfs-4k-upgraded": ("made with bigtime=0,nrext64=0, then xfs_admin -O", "clean", 300, "Inodes of both forms beside each other after a feature was turned on"),
    "xfs-4k-v5-no-ftype": ("-m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 7.3", "clean", 300, "v5 without file types in directories"),
    "xfs-4k-ftype-unannounced": ("-m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 4.1", "clean", 300, "v5 directories with file types that no feature bit announces; a kernel of today refuses it"),
    "xfs-4k-edit-orphans-lost": ("-n parent=0; field edit", "clean (edited)", 300, "Orphans without a name on the unlinked lists; xfs_repair moves them to lost+found"),
    "xfs-4k-edit-leaf-one": ("-m rmapbt=0; field edit", "clean (edited)", 300, "An extent tree leaf with one record"),
    "xfs-4k-edit-grow-cut": ("xfs_growfs, then field edit", "clean (edited)", 300, "Backup superblocks as an interrupted growfs leaves them"),
    "xfs-4k-dirty-growfs-rt": ("-m metadir=1 -r rtdev=; xfs_growfs -R, then the cut", "dirty log", "300+96", "A grown realtime section that only the log knows"),
    "xfs-4k-quota-rt": ("-m metadir=1 -r rtdev=; uquota", "clean", "300+96", "Realtime limits, use and timer in a dquot"),
    "xfs-4k-quota-never-mounted": ("-m uquota; never mounted read-write", "clean", 300, "Quota on, and a quota file without a block"),
    "xfs-4k-quota-one-block": ("uquota, two low ids", "clean", 300, "A quota file of one block"),
    "xfs-4k-edit-quota-edge": ("uquota; field edit", "clean (edited)", 300, "The dquot of the highest id"),
    "xfs-4k-quota-no-bigtime": ("-m bigtime=0; uquota", "clean", 300, "Quota timers in seconds"),
    "xfs-4k-no-ftype": ("-m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 3.10", "clean", 300, "v5 inodes with a flush counter, which a kernel of today refuses; no file types in directories"),
    "xfs-4k-ftype-moved": ("field edits of every superblock", "clean (edited)", 300, "v5 whose file type bit is the v4 one"),
    "xfs-4k-meta-uuid": ("xfs_admin -U after the format", "clean", 300, "A changed UUID: metadata keeps the old one in sb_meta_uuid"),
    "xfs-4k-label12": ("-L of 12 bytes, some above 0x7f; -i maxpct=0", "clean", 300, "A label that fills its field and is not ASCII, no limit on inode space"),
    "xfs-4k-needsrepair": ("sb NEEDSREPAIR set by xfs_admin -O cut off", "clean", 300, "NEEDSREPAIR: the driver refuses, xfs_repair clears it"),
    "xfs-4k-fresh": ("(defaults), never mounted read-write", "clean", 300, "A volume as mkfs leaves it: the first log record, never used inodes, lsn 0"),
    # case-insensitive
    "xfs-4k-ci": ("-n version=ci", "clean", 300, "ASCII case-insensitive names on v5: block, leaf and node form, bytes above 0x7f, parent pointers"),
    # v4
    "xfs-4k-v4": ("-m crc=0 -l size=854b -n ftype=0 -i size=512", "clean", 300, "Version 4: every structure without checksums, v2 inodes, directory entries without a type"),
    "xfs-4k-v4-bits": ("-m crc=0 -n ftype=1 -i align=1,projid32bit=0,attr=2 -l lazy-count=0 -d su=64k,sw=2 -s size=4096", "clean", 600, "Version 4 feature bits that are off in xfs-4k-v4"),
    "xfs-512-v4": ("-m crc=0 -b size=512; mount with usrquota", "clean", 300, "512-byte blocks: the smallest tree and attribute blocks, symlinks of two blocks"),
    "xfs-4k-v4-ci": ("-m crc=0 -n version=ci", "clean", 300, "Case-insensitive names on v4 (the BORG bit)"),
    "xfs-4k-v4-rt": ("-m crc=0 -r rtdev=,extsize=4096; field edit of a link's size", "clean (edited)", "300+64", "Version 4 with a realtime device: an extent tree of a realtime file, and links with bytes that a careless reader takes for more"),
    "xfs-4k-v4-attr1": ("-m crc=0 -s size=1024 -i attr=1", "clean", 300, "The fixed attribute fork offset"),
    "xfs-4k-v4-log1": ("-m crc=0 -l version=1", "clean", 300, "Version 1 log records; no attribute, so the version bit stays clear"),
    "xfs-4k-v4-quota": ("-m crc=0; mount with prjquota", "clean", 300, "v4 project quota alone: the slot it shares with group quota, and its flag bits"),
    "xfs-4k-v4-quota-group": ("-m crc=0; mount with usrquota,grpquota", "clean", 300, "v4 user and group quota: dquot blocks without a checksum"),
    "xfs-4k-v4-edit-sb": ("-m crc=0; field edit", "clean (edited)", 300, "sb_features2 without its copy in sb_bad_features2, the quota bit"),
    "xfs-4k-v4-edit-sb-misplaced": ("-m crc=0 -n ftype=0 -i projid32bit=0 -l lazy-count=0; field edit", "clean (edited)", 300, "The features2 bits in sb_bad_features2 alone"),
    "xfs-4k-v4-edit-sb-morebits": ("-m crc=0 -n ftype=0; field edit", "clean (edited)", 300, "sb_features2 that MOREBITS does not announce"),
    "xfs-4k-v4-edit-inode": ("-m crc=0; field edits", "clean (edited)", 300, "v4 inodes with v1 cores, DMAPI fields, flush counters"),
    "xfs-4k-xfsprogs-1-3-0": ("mkfs.xfs of xfsprogs 1.3.0 -d unwritten=0, written by Linux 2.6.12", "clean", 300, "The past format without unwritten extents, attr2 and lazy counters"),
    "xfs-4k-kernel-2-6-12": ("-m crc=0 with xfsprogs 1.3.0, written by Linux 2.6.12", "clean", 300, "Version 1 inodes written by a driver of their time"),
    "xfs-4k-kernel-3-10": ("-m crc=1 with xfsprogs 3.2.4, written by Linux 3.10", "clean", 300, "The AGFL ring of 118 slots, wrapped; inode chunks logged as buffers. Its inodes hold a flush counter that a kernel of today refuses"),
    "xfs-4k-kernel-4-1": ("-m crc=1 with xfsprogs 3.2.4, written by Linux 4.1", "clean", 300, "Remote value blocks with an lsn"),
    # quota
    "xfs-4k-quota": ("-m metadir=1; mounts with uquota,gquota,pquota", "clean", 300, "Dquots of the three types in the metadata directory: limits, timers, holes, large ids"),
    "xfs-4k-quota-user": ("-m metadir=0; mount with usrquota", "clean", 300, "User quota alone, enforced"),
    "xfs-4k-quota-noenforce": ("-m metadir=0; mount with uqnoenforce", "clean", 300, "User quota counted, not enforced"),
    "xfs-4k-quota-group": ("-m metadir=0; mount with grpquota", "clean", 300, "Group quota alone"),
    "xfs-4k-quota-project": ("-m metadir=0; mount with prjquota", "clean", 300, "Project quota alone"),
    "xfs-4k-quota-off": ("-m metadir=0; quota, then a mount without", "clean", 300, "Quota inodes left behind with the flags cleared"),
    "xfs-4k-quota-unchecked": ("-m metadir=0; quota flags without the checked bit", "clean (edited)", 300, "A quota file that is due for a quotacheck"),
    "xfs-4k-quota-btree": ("-m metadir=0; many ids far apart", "clean", 300, "Quota files as B-trees of two and three levels"),
    "xfs-4k-quota-bigtime": ("bigtime added with xfs_admin after quota was used", "clean", 300, "Timers of both forms"),
    "xfs-4k-edit-quota": ("-m metadir=0; field edits of dquots", "clean (edited)", 300, "Counters, timers, warnings and padding at their limits"),
    "xfs-4k-edit-quota-hole": ("-m metadir=0; field edit of the quota file's extents", "clean (edited)", 300, "A quota file without its first block, so without a root dquot"),
    "xfs-4k-edit-quota-v4bits-project": ("-m metadir=0; field edit of sb_qflags", "clean (edited)", 300, "The v4 project quota bits on a v5 volume"),
    "xfs-4k-edit-quota-v4bits-group": ("-m metadir=0; field edit of sb_qflags", "clean (edited)", 300, "The v4 group quota bits on a v5 volume"),
    # realtime
    "xfs-4k-rt": ("-m metadir=0 -r rtdev=,extsize=4096", "clean", "300+64", "The realtime device without groups: bitmap and summary files without headers"),
    "xfs-4k-rt-ext28k": ("-m metadir=0 -r rtdev=,extsize=28k, a size that is no multiple", "clean", "300+64", "Realtime extents of seven blocks, a tail that no extent uses"),
    "xfs-4k-rt-full": ("-m metadir=0,rmapbt=0,reflink=0 -r rtdev=,extsize=1g", "clean", "300+4096", "A realtime device of four extents of 1 GiB, the largest size, without a free one"),
    "xfs-4k-rt-bitmap": ("-m metadir=0 -r rtdev=, 160000 extents", "clean", "300+640", "A bitmap of several blocks, free runs over word and block boundaries, one bitmap full"),
    "xfs-4k-rtgroups": ("-m metadir=1,rmapbt=1,reflink=1 -r rtdev=,rgsize=16m", "clean", "300+72", "Realtime groups: superblock, bitmap and summary with headers, reverse map and refcount trees, a short last group"),
    "xfs-4k-rtgroups-trees3": ("-m metadir=1,rmapbt=1,reflink=1 -r rtdev=", "clean", "300+256", "A realtime reverse map tree of three levels"),
    "xfs-4k-rtgroups-many": ("-m metadir=1 -r rtdev=, 200 groups", "clean", "300+3200", "A realtime metadata directory in block form"),
    "xfs-4k-rtgroups-min": ("-m metadir=1 -r rtdev=,size=64k,rgsize=8k", "clean", "300+1", "Realtime groups of two extents"),
    "xfs-4k-rtgroups-max": ("-m metadir=1 -r rtdev=,rgsize=8796093018112", "clean", "1500+64", "A realtime group size of 2^31-1 blocks: a bitmap of 259 MiB on the data device, which must leave every AG room"),
    "xfs-4k-rtgroups-count": ("-m metadir=1 -r rtdev=,rgsize=8k; field edits", "clean (edited)", "300+1", "sb_rgcount at its largest"),
    "xfs-4k-rtgroups-meta-uuid": ("-m metadir=1 -r rtdev=; xfs_admin -U", "clean", "300+64", "The realtime superblock after a UUID change"),
    "xfs-4k-rt-edit": ("-r rtdev=; field edits", "clean (edited)", "300+64", "A free extent counter that is off, a directory hint that is no multiple of the realtime extent"),
    "xfs-4k-zoned": ("-r zoned=1,rtdev= on an ordinary disk", "clean", "300+1280", "A zoned realtime device: groups as zones, no bitmap, used block counters, zone gaps off"),
    "xfs-4k-zoned-gaps-bit": ("xfs-4k-zoned with 16 zones, then the ZONE_GAPS bit set in every superblock", "clean", "300+256", "The bit for gaps on zones that have none"),
    "xfs-4k-zoned-gaps": ("-r rtdev= on a null_blk with zone capacity below its size, in the VM, then copied to an ordinary disk", "clean", "300+256", "Zones with a gap"),
    "xfs-4k-zoned-internal": ("-r zoned=1 on one device", "clean", 1600, "The realtime section behind the data section of one device; five groups"),
    "xfs-4k-zoned-reset": ("-r zoned=1", "clean (edited)", 300, "A full zone whose counter of used blocks is 0: the mount finishes the reset"),
    # log geometry
    "xfs-4k-extlog": ("-l logdev=,size=64m -r rtdev=", "clean", "300+64+64", "A log on its own device, beside a realtime device"),
    "xfs-4k-log-su": ("-l su=64k", "clean", 300, "Records padded to a log stripe unit"),
    "xfs-4k-log-su256k": ("-l su=256k", "clean", 300, "The largest log stripe unit"),
    "xfs-4k-log-ag0": ("-l agnum=0", "clean", 300, "The log at the start of the volume"),
    "xfs-4k-log-min": ("--unsupported -d agcount=1 -l size=2001b, 16 MiB", "clean", 16, "The smallest volume, with the smallest log mkfs takes for the default features"),
    "xfs-4k-log-512": ("--unsupported -m rmapbt=0,reflink=0,metadir=0 -n parent=0 -i nrext64=0,exchange=0 -d agcount=1 -l size=512b, 16 MiB", "clean", 16, "A log of 512 blocks, the least the format takes"),
    "xfs-4k-log-max": ("--unsupported -l size=2038m -d agcount=1 (sparse)", "clean", 4096, "The largest log (almost all zero)"),
    "xfs-4k-log-sizes": ("mount with logbsize=16k", "clean", 300, "Records of the smallest buffer size"),
    "xfs-4k-log-end": ("a log written round once; the last mount's unmount record ends the ring", "clean", 300, "Head at the wrap point of a clean log full of older cycles"),
    "xfs-4k-log-end-dirty": ("the same, two blocks before the end; $EDIT log-append", "dirty log (edited)", 300, "The last record ends at the last block, and no unmount record follows"),
    "xfs-4k-log-old-mkfs": ("mkfs.xfs 3.2.4 -l su=64k", "clean", 300, "An unmount record longer than its h_size"),
    "xfs-4k-log-zeroed": ("$EDIT log-zero", "clean (edited)", 300, "A log of zeros"),
    "xfs-4k-log-edit-crc": ("field edit of the clean log's unmount record", "clean (edited)", 300, "A wrong checksum that is not zero"),
    "xfs-4k-log-edit": ("field edits of the clean log's unmount record", "clean (edited)", 300, "A wrong checksum, other formats, reserved bytes"),
    "xfs-4k-log-irix": ("field edits of the clean log's unmount record", "clean (edited)", 300, "A header without a UUID and format"),
    "xfs-4k-log-cycle-max": ("field edits: every cycle number near 0xffffffff", "clean (edited)", 300, "The cycle number at its largest"),
    # dirty logs from the driver
    "xfs-4k-dirty": ("fsync, then the VM is cut off", "dirty log", 300, "A small dirty log: buffers of the common types, inodes, inode creation"),
    "xfs-4k-dirty-regions": ("-n size=65536,parent=0", "dirty log", 300, "One checkpoint over several records with a folder block of 64 KiB in 257 regions"),
    "xfs-4k-dirty-many": ("many transactions, then the cut", "dirty log", 300, "Checkpoints over several records, relogged and cancelled buffers, large directories and attributes in the log"),
    "xfs-4k-dirty-wrapped": ("--unsupported -l size=2001b; many transactions, then the cut", "dirty log", 300, "A dirty log over the end of the ring, a record over the end"),
    "xfs-4k-dirty-one-cycle": ("--unsupported -l size=2001b; the cut where the last record ends the ring", "dirty log", 300, "A dirty log whose first and last block carry one cycle"),
    "xfs-4k-dirty-256k": ("mount with logbsize=256k, large checkpoints", "dirty log", 300, "Records with extended headers, at the largest size"),
    "xfs-4k-dirty-reserved": ("mount with logbsize=256k; field edit", "dirty log (edited)", 300, "A record with extended headers whose reserved bytes are not zero"),
    "xfs-4k-dirty-dirblk": ("-n size=65536; mount with logbsize=128k; the cut after directory changes", "dirty log", 300, "Buffer items of more than one bitmap word, in records of 128 KiB"),
    "xfs-4k-dirty-split": ("-n size=65536; mount with logbsize=16k; the cut after directory changes", "dirty log", 300, "A 64 KiB directory block as one region over more than two records"),
    "xfs-4k-dirty-quotaoff": ("-m crc=0 -n ftype=0, written by Linux 3.10; mount with uquota; xfs_quota off, then the cut", "dirty log", 300, "Quotaoff items: no driver of today writes them"),
    "xfs-4k-dirty-extlog": ("-l logdev=; the cut", "dirty log", "300+64", "A dirty log on its own device"),
    "xfs-4k-dirty-v4": ("-m crc=0; the cut", "dirty log", 300, "Records without checksums, v2 inodes, inode chunks logged as buffers"),
    "xfs-4k-dirty-quota": ("mount with uquota,gquota,pquota; the cut", "dirty log", 300, "Dquot items and quota file buffers"),
    "xfs-4k-dirty-meta-uuid": ("xfs_admin -U, then the cut", "dirty log", 300, "Record headers with the new UUID, metadata with the old one; one checkpoint in one record"),
    "xfs-4k-dirty-growfs": ("xfs_growfs, then the cut", "dirty log", 400, "A grown volume whose new AG count is in the log alone"),
    "xfs-4k-dirty-orphans": ("open unlinked files; the cut", "dirty log", 300, "Inodes on the unlinked lists"),
    "xfs-4k-dirty-cow": ("a copy-on-write cut before its remap", "dirty log", 300, "CoW staging records left behind"),
    "xfs-4k-dirty-rt": ("-m metadir=0 -r rtdev=; the cut", "dirty log", "300+64", "Bitmap and summary buffers without headers"),
    "xfs-4k-dirty-rtgroups": ("-m metadir=1,rmapbt=1,reflink=1 -r rtdev=; the cut", "dirty log", "300+64", "Realtime items and buffers with headers"),
    "xfs-4k-dirty-intents": ("a debugger break between an intent and its done item", "dirty log", 300, "Unfinished intents the driver left: extent free, reverse map, refcount, block map, attribute, exchange"),
    "xfs-4k-dirty-old-kernel": ("-m crc=1, Linux 3.10; the cut", "dirty log", 300, "Items older drivers wrote: inode chunks as buffers, old transaction types"),
    "xfs-4k-dirty-32bit": ("records in the 32-bit layout, $EDIT log-append", "dirty log (edited)", 300, "Items with the sizes of a 32-bit kernel"),
    # dirty logs made with log-append or an edit
    "xfs-4k-log-append": ("$EDIT log-append", "dirty log (edited)", 300, "One transaction with unusual ops: reserved bytes, ops of other transactions, odd flags"),
    "xfs-4k-log-append-empty": ("$EDIT log-append", "dirty log (edited)", 300, "A log whose only transaction has no item"),
    "xfs-4k-log-append-minimal": ("$EDIT log-append", "dirty log (edited)", 300, "A log whose only transaction has one quotaoff item"),
    "xfs-4k-v4-log-append": ("-m crc=0; $EDIT log-append", "dirty log (edited)", 300, "v2 inode items against the flush counter of the inode on the disk"),
    "xfs-4k-log-append-done": ("$EDIT log-append", "dirty log (edited)", 300, "Intents with their done item, a done item alone: recovery has nothing to finish"),
    "xfs-4k-log-append-efi": ("$EDIT log-append", "dirty log (edited)", 300, "Extent free intents that recovery finishes, of one extent and many"),
    "xfs-4k-log-append-maps": ("$EDIT log-append", "dirty log (edited)", 300, "Reverse map, refcount, block map and exchange intents that recovery finishes"),
    "xfs-4k-log-append-efi-none": ("$EDIT log-append", "dirty log (edited)", 300, "An extent free intent without an extent"),
    "xfs-4k-log-append-xattrs": ("sb LOG_XATTRS set, $EDIT log-append", "dirty log (edited)", 300, "Logged attribute operations"),
    "xfs-4k-dirblk-split": ("--unsupported -m finobt=0,rmapbt=0,reflink=0 -n size=8192", "clean", 128, "A folder block in two extents that do not touch"),
    "xfs-4k-dirty-swapext": ("--unsupported -m rmapbt=0", "dirty log", 128, "Two files that exchanged their extent trees just before the crash"),
    "xfs-4k-log-append-rmt": ("$EDIT log-append", "dirty log (edited)", 300, "A change to a block that holds an attribute's value"),
    "xfs-4k-log-append-unmount": ("$EDIT log-append", "dirty log (edited)", 300, "An unmount op between those of a transaction"),
    "xfs-4k-log-append-untyped": ("$EDIT log-append", "dirty log (edited)", 300, "A buffer item of a type that does not exist"),
    "xfs-4k-log-append-items": ("$EDIT log-append", "dirty log (edited)", 300, "Buffer and inode items against a newer block on the disk, unknown types, reserved fields"),
    "xfs-4k-log-append-uuid": ("$EDIT log-append", "dirty log (edited)", 300, "A buffer item against a newer block that carries another UUID"),
    "xfs-4k-log-torn": ("a dirty log with the last record damaged", "dirty log (edited)", 300, "A torn write at the head"),
    "xfs-4k-log-torn-only": ("a clean log with one damaged record behind it", "clean log (edited)", 300, "A torn write that leaves nothing to replay"),
    "xfs-4k-log-torn-tail": ("a dirty log with the tail record damaged", "dirty log (edited)", 300, "An overwritten tail"),
    "xfs-4k-log-hole": ("a dirty wrapped log with a hole", "dirty log (edited)", 300, "A record that was never written between others"),
    "xfs-4k-log-crc-pad": ("a dirty log with checksums over the other header size", "dirty log (edited)", 300, "The checksum an older 32-bit writer computed"),
    # field edits
    "xfs-4k-edit-sb": ("field edits, several fields that do not overlap", "clean (edited)", 300, "Reserved and unused superblock and AG header fields, the LOG_XATTRS bit on a clean log"),
    "xfs-4k-edit-sb-compat": ("field edit", "clean (edited)", 300, "An unknown compat bit: the driver warns at every mount, so it is alone"),
    "xfs-4k-edit-sb-shared": ("field edit", "clean (edited)", 300, "sb_flags: a read-only volume"),
    "xfs-4k-edit-sb-inprogress": ("field edit", "clean (edited)", 300, "sb_inprogress left set"),
    "xfs-4k-edit-ro-compat": ("field edit", "clean (edited)", 300, "An unknown ro_compat bit: read-only mounts alone"),
    "xfs-4k-edit-attr": ("field edits", "clean (edited)", 300, "Attribute forms no writer of today leaves"),
    "xfs-4k-edit-dir": ("field edits", "clean (edited)", 300, "Directory forms no writer of today leaves"),
    "xfs-4k-edit-inode": ("field edits", "clean (edited)", 300, "Inode fields at their limits"),
    "xfs-4k-edit-orphans": ("field edits of the AGI and inodes", "clean (edited)", 300, "Unlinked lists on a clean volume"),
}

# (slug, what must hold): `r` a pattern of the rule (its first alternative, `xfs:` left out), `t` one of the scenario, `a` the area,
# `e` True for a case only a field edit makes, `o` for one only a writer makes. The order counts.
D = r"log\.state=dirty"
ROUTES = [
    # six plain forms that need a volume without parent pointers, or steps that the dense base disk does not have
    ("xfs-4k-plain-forms", dict(a="ATTR", t=r"^(shortform fork of the last total size that fits|Attr fork of one extent \(a single leaf block\) versus several)")),
    ("xfs-4k-plain-forms", dict(a="DIR", t=r"^(Shortform entry offsets: each stored offset|directory data fork in extents format against btree|several names \(hard links\) for one inode with the same ftype in different)")),
    ("xfs-4k-plain-forms", dict(a="SPECIAL", t=r"^RENAME_WHITEOUT leaves")),
    ("xfs-4k-dirty-regions", dict(a="LOG", t=r"^a checkpoint with many items over many records and a buffer item")),
    ("xfs-4k-zoned-gaps-bit", dict(a="SB", t=r"ZONE_GAPS \(0x400\) set with the zone capacity equal")),
    ("xfs-4k-log-end-dirty", dict(r=r"state=dirty & xfs:log\.ends_at_log_end|state=dirty & log\.ends_at_log_end")),
    ("xfs-512-v4", dict(r=r"xattr\.form=node & xattr\.(levels>=2|node_full)")),
    ("xfs-4k-dirty-rtgroups", dict(r=r"log\.buf\.type\.sb>0$", t=r"^superblock buffer item")), ("xfs-4k-dirty-reserved", dict(r=r"state=dirty & .*reserved_nonzero")),
    ("xfs-4k-rt-ext28k", dict(r=r"data\.unwritten & data\.hole_middle.*!sb\.incompat\.metadir", a="RT")), ("xfs-4k-rt", dict(r=r"!sb\.incompat\.metadir", a="RT")),
    ("xfs-4k-v4-attr1", dict(r=r"!xfs:sb\.features2_bit\.lazysbcount")),
    ("xfs-4k-quota-rt", dict(r=r"quota\.user\.rt$")), ("xfs-4k-quota-never-mounted", dict(r=r"quota\.user\.no_blocks")), ("xfs-4k-quota-one-block", dict(r=r"quota\.user\.blocks=1$")),
    ("xfs-4k-edit-quota-edge", dict(r=r"quota\.user\.id_max=4294967295")), ("xfs-4k-quota-project", dict(r=r"quota\.project\.dquots>0", a="SB")),
    ("xfs-4k-no-ftype", dict(r=r"v3_flushiter")), ("xfs-4k-ftype-unannounced", dict(r=r"ftype_unannounced")), ("xfs-4k-v5-no-ftype", dict(r=r"version=5 & .*dir\.no_ftype")),
    ("xfs-4k-edit-orphans-lost", dict(r=r"agi\.unlinked_(chain_max|buckets)", a="AG", e=True)), ("xfs-4k-edit-leaf-one", dict(r=r"leaf_one_record")), ("xfs-4k-edit-grow-cut", dict(r=r"secondary_inprogress")),
    ("xfs-4k-dirty-growfs-rt", dict(r=r"sb_raises_rgcount")), ("xfs-4k-dirty-rtgroups", dict(r=r"dbroot_rtrmap")), ("xfs-4k-quota-no-bigtime", dict(r=r"!quota\.user\.bigtime")),
    ("xfs-4k-growfs", dict(r=r"secondary_stale")), ("xfs-4k-label12", dict(r=r"label_bytes=12")), ("xfs-4k-bmap", dict(r=r"data\.levels=3")),
    ("xfs-4k-trees", dict(r=r"bno_level_max=2")), ("xfs-4k-edit-inode", dict(r=r"nlink=214748364")),
    # what no one dirty log holds with the rest: one record, a transaction cut in half, the old widths and types
    ("xfs-1k-huge", dict(r=r"inumber_ffffffff")), ("xfs-1k-huge-edit", dict(r=r"inumber_top_byte")), ("xfs-4k-log-edit-crc", dict(r=r"state=clean & log\.rec\.crc_bad")),
    ("xfs-4k-dirblk-split", dict(r=r"dirblk_split")), ("xfs-4k-dirty-swapext", dict(r=r"field\.downer")), ("xfs-4k-log-append-rmt", dict(r=r"type\.attr_rmt")),
    ("xfs-4k-log-append-unmount", dict(r=r"op\.unmount_inside")), ("xfs-4k-log-append-untyped", dict(r=r"buf\.type\.unknown")),
    ("xfs-4k-dirty-meta-uuid", dict(r=D + r".*one_record")), ("xfs-4k-log-append", dict(r=D + r".*tx\.uncommitted")),
    ("xfs-4k-dirty-big-counts", dict(r=D + r".*log\.inode\.nrext64$")), ("xfs-4k-dirty-v4", dict(r=D + r".*inode\.(legacy_time|small_counters)")), ("xfs-4k-dirty-old-kernel", dict(r=D + r".*older_type")),
    ("xfs-4k-stripe", dict(r=r"rootino_first & sb\.unit>0")),
    ("xfs-4k-no-metadir", dict(r=r"rootino_first & inode\.role=rbitmap")), ("xfs-4k-no-parent", dict(r=r"!sb\.incompat\.parent")),
    ("xfs-4k-rtgroups", dict(r=r"!sb\.incompat\.zoned")), ("xfs-4k-zoned", dict(r=r"rtreserved=0")),
    # past writers
    ("xfs-4k-kernel-2-6-12", dict(r=r"(inode\.version=1|!sb\.versionnum_bit\.morebits)$", e=False)),
    ("xfs-4k-kernel-4-1", dict(r=r"rmt_lsn_set")), ("xfs-4k-xfsprogs-1-3-0", dict(r=r"!sb\.versionnum_bit\.extflg", e=False)),
    ("xfs-4k-dirty-old-kernel", dict(r=D + r".*!log\.buf\.flag\.inode_buf")), ("xfs-4k-log-old-mkfs", dict(r=r"len_above_size")),
    ("xfs-4k-dirty-rtgroups", dict(r=r"rt\.refcount\.cow")), ("xfs-4k-dirty-orphans", dict(r=r"(unlinked_chain|& log\.buf\.flag\.inode_buf>0$)", e=False)),
    (BASE, dict(r=r"(features_log_incompat=0|rt\.device=none)")), ("xfs-4k-dirty", dict(r=D + r".*!log\.wrapped")),
    ("xfs-4k-ftype-moved", dict(r=r"!sb\.incompat\.ftype & sb\.features2_bit\.ftype")), ("xfs-4k-no-ftype", dict(r=r"version=5 & !sb\.incompat\.ftype")),
    ("xfs-4k-fresh", dict(r=r"rmapbt\.levels_max=1 ")), ("xfs-4k-rtgroups", dict(r=r"flag2\.metadata & inode\.type=file")),
    ("xfs-4k-no-parent", dict(r=r"dir\.name_max=255 & dir\.name_min=1")),
    ("xfs-4k-attr-dir", dict(r=r"xattr\.local_name_255")), ("xfs-4k-log-append", dict(r=r"ops_mismatch")), ("xfs-4k-edit-attr", dict(r=r"acl\.perm_high")), ("xfs-4k-inode1k", dict(r=r"xattr\.max_entry")), ("xfs-4k-long-extent", dict(r=r"max_blocks=2097151")),
    # dirty logs: made by hand
    ("xfs-4k-log-crc-pad", dict(r=r"crc_other_size")), ("xfs-4k-log-torn-tail", dict(r=r"tail_crc_bad")), ("xfs-4k-log-torn-only", dict(r=r"^log\.torn_crc$")), ("xfs-4k-log-torn", dict(r=r"torn_crc")),
    ("xfs-4k-log-hole", dict(r=r"log\.hole")), ("xfs-4k-dirty-32bit", dict(r=r"layout32")),
    ("xfs-4k-log-append-xattrs", dict(r=D + r".*(attri|xattrs)")),
    ("xfs-4k-dirty-rtgroups", dict(r=D + r".*(efi_rt|realtime|metadir & log\.buf\.type\.rt|xmi>0 & sb\.rblocks)")),
    ("xfs-1k-huge", dict(r=r"inumber_ffffffff")), ("xfs-1k-huge-edit", dict(r=r"inumber_top_byte")), ("xfs-4k-log-edit-crc", dict(r=r"state=clean & log\.rec\.crc_bad")),
    ("xfs-4k-log-append-unmount", dict(r=r"op\.unmount_inside")), ("xfs-4k-log-append-untyped", dict(r=r"buf\.type\.unknown")),
    ("xfs-4k-dirty-meta-uuid", dict(r=D + r".*meta_uuid")),
    ("xfs-4k-dirty-intents", dict(r=D + r".*(log\.open|item\.(efi|bui))", o=True)),
    ("xfs-4k-log-append-minimal", dict(r=D + r".*quotaoff\.flags=0")), ("xfs-4k-log-append-empty", dict(r=D + r".*tx\.empty")),
    ("xfs-4k-log-append-efi-none", dict(r=D + r".*efi\.extents_min=0")),
    ("xfs-4k-log-append-done", dict(r=D + r".*(log\.(done|orphan_done)\.|efi\.split)")), ("xfs-4k-dirty-quotaoff", dict(r=D + r".*item\.quotaoff>0$")),
    ("xfs-4k-log-append-efi", dict(r=D + r".*(log\.(open\.)?efi|item\.efi)")),
    ("xfs-4k-log-append-maps", dict(r=D + r".*(log\.(open|rui|cui|bui|xmi)\.|item\.(rui|cui|bui|xmi))")),
    ("xfs-4k-v4-log-append", dict(r=D + r".*version=4 & log\.inode\.flushiter")),
    ("xfs-4k-dirty-quota", dict(r=D + r".*(dquot|quota)")),
    ("xfs-4k-log-append-uuid", dict(r=D + r".*buf\.other_uuid")), ("xfs-4k-log-append-items", dict(r=D + r".*(log\.(buf|inode)\.|orphan)", e=True)), ("xfs-4k-log-append-items", dict(r=D + r".*(disk_newer|aowner|downer)")),
    ("xfs-4k-dirty-one-cycle", dict(r=D + r".*same_cycle")), ("xfs-4k-dirty-wrapped", dict(r=D + r".*(wrap|stale)")),
    ("xfs-4k-log-append", dict(r=D + r".*log\.(op|tx|rec)\b", e=True)),
    # dirty logs: the driver's, cut off
    ("xfs-4k-dirty-v4", dict(r=D + r".*(sb\.version=4|inode\.version\.2)")), ("xfs-4k-dirty-extlog", dict(r=D + r".*external")),
    ("xfs-4k-dirty-rt", dict(r=D + r".*(type\.rtbitmap|type\.rtsummary)")),
    ("xfs-4k-dirty-256k", dict(r=D + r".*(len_max>32768|=262144)")), ("xfs-4k-dirty", dict(r=D + r".*len_min<=32768")),
    ("xfs-4k-dirty-dirblk", dict(r=D + r".*map_size_max>=(2|16)")), ("xfs-4k-dirty-orphans", dict(r=D + r".*unlinked")),
    ("xfs-4k-dirty-orphans", dict(r=r"(unlinked_buckets>0|inode\.nlink=0)", e=False)),
    ("xfs-4k-dirty-split", dict(r=D + r".*middle_piece")),
    ("xfs-4k-dirty-many", dict(r=D + r".*(cancel|relogged|records_max|split|dir_|da_node|attr_leaf|dbroot|committed>=|runs_max|partial|interleaved|mixed|icreate\.count_min)")),
    ("xfs-4k-dirty", dict(r=D)), ("xfs-4k-dirty-cow", dict(r=r"(refcountbt\.cow|owner\.cow|refcount\.cow)")),
    ("xfs-4k-dirty-growfs", dict(a="LOG", t=r"growfs")), ("xfs-4k-dirty-rtgroups", dict(a="LOG", t=r"(rtgroups|realtime)")),
    ("xfs-4k-dirty-many", dict(a="LOG", t=r"cancel table")),
    # log geometry and clean logs
    ("xfs-4k-log-zeroed", dict(r=r"log\.state=zeroed")), ("xfs-4k-extlog", dict(r=r"log\.external")),
    ("xfs-4k-log-irix", dict(r=r"fs_uuid_null")), ("xfs-4k-log-cycle-max", dict(r=r"4294967295$", a="LOG")),
    ("xfs-4k-log-edit", dict(r=r"log\.rec\.(crc_bad|fmt|reserved)")), ("xfs-4k-log-edit", dict(r=r"state=clean & log\.rec\.(crc_bad|fmt)")),
    ("xfs-4k-log-ag0", dict(r=r"log_ag=0")), ("xfs-4k-log-min", dict(a="LOG", r=r"sb\.logblocks=2001")), ("xfs-4k-log-min", dict(r=r"sb\.dblocks=4096")),
    ("xfs-4k-log-512", dict(r=r"log\.blocks=4096$")), ("xfs-4k-log-max", dict(r=r"log\.blocks=4173824")), ("xfs-4k-log-min", dict(r=r"log\.blocks<=")), ("xfs-4k-log-su256k", dict(r=r"logsunit=262144")), ("xfs-4k-log-su", dict(r=r"logsunit>1")),
    ("xfs-4k-log-sizes", dict(r=r"rec\.size_max=16384")), ("xfs-4k-log-end", dict(r=r"ends_at_log_end")), ("xfs-4k-log-end", dict(r=r"long_stale_cycles")),
    ("xfs-4k-sector4k", dict(r=r"(logsectsize=4096|logsectlog=12)")), ("xfs-4k-v4-log1", dict(r=r"!sb\.versionnum_bit\.(logv2|attr)\b")),
    ("xfs-4k-log-su", dict(r=r"header_blocks_max>=2")), ("xfs-4k-v4", dict(r=r"version=4 & log\.rec")),
    ("xfs-4k-fresh", dict(r=r"(log\.fresh|sb\.lsn=0|free_slot_untouched|tail_is_self)")),
    # zoned and realtime
    ("xfs-4k-zoned-reset", dict(t=r"power loss before the zone reset")),
    ("xfs-4k-zoned-gaps", dict(r=r"zone_gaps$")), ("xfs-4k-zoned-internal", dict(r=r"zoned & (sb\.rtstart>0|rt\.device=internal|sb\.rgcount=5)")),
    ("xfs-4k-zoned", dict(r=r"zoned")), ("xfs-4k-zoned", dict(a="ZONED")),
    ("xfs-4k-rt-edit", dict(r=r"(frextents_off|sb\.rextsize>1.*extsz)")), ("xfs-4k-rt-edit", dict(a="INODE", r=r"rextsize>1")),
    ("xfs-4k-rtgroups-min", dict(r=r"rgextents=2$")), ("xfs-4k-rtgroups-max", dict(r=r"rgextents=2147483647")), ("xfs-4k-rtgroups-count", dict(r=r"rgcount=4294967295")), ("xfs-4k-rtgroups-meta-uuid", dict(r=r"rt\.sb.*meta_uuid$")),
    ("xfs-4k-rtgroups-many", dict(r=r"dir_form=block")),
    ("xfs-4k-rt-full", dict(r=r"=1073741824")), ("xfs-4k-rt-ext28k", dict(r=r"(!sb\.rextsize_power|rt_tail|rblocks>0 & sb\.rextsize>1)")),
    ("xfs-4k-rt-bitmap", dict(r=r"rt\.bitmap_(blocks>=2|partial|word|block)")),
    ("xfs-4k-rt", dict(r=r"(rblocks>0|!rt\.(bitmap|summary)_header|newrtbm|rt\.device=external$)", a="RT")), ("xfs-4k-rt", dict(r=r"newrtbm")),
    ("xfs-4k-rtgroups", dict(r=r"(sb\.rgcount|rt\.|metatype=rt|meta_btree|rtinherit|flag\.realtime|_rt_|rt_group)")),
    # quota
    ("xfs-4k-edit-quota-v4bits-project", dict(r=r"version=5 & sb\.qflags=56\b")), ("xfs-4k-edit-quota-v4bits-group", dict(r=r"version=5 & sb\.qflags=112\b")),
    ("xfs-4k-v4-quota-group", dict(r=r"version=4.*quota\.(user|group)", e=False)),
    ("xfs-4k-v4-quota", dict(r=r"version=4.*(quota|qflag)", e=False)),
    ("xfs-4k-edit-quota-hole", dict(r=r"hole_at_zero", e=True)), ("xfs-4k-edit-quota", dict(r=r"quota\.", e=True)), ("xfs-4k-quota-noenforce", dict(r=r"qflags=5")), ("xfs-4k-quota-user", dict(r=r"qflags=7")),
    ("xfs-4k-quota-group", dict(r=r"qflags=448")), ("xfs-4k-quota-project", dict(r=r"qflags=1544")), ("xfs-4k-quota-off", dict(r=r"qflags=0 & quota\.user")),
    ("xfs-4k-quota-unchecked", dict(r=r"!sb\.qflag\.uquota_chkd")), ("xfs-4k-quota-btree", dict(r=r"quota\.user\.(format=btree|levels)")),
    ("xfs-1k-blocks", dict(r=r"quota\.per_block=7 ")), ("xfs-4k-quota-bigtime", dict(r=r"legacy_nonroot")),
    ("xfs-4k-quota", dict(r=r"(quota\.(user|group|project|metadir)|metatype=(usr|grp|prj)quota)")), ("xfs-4k-quota", dict(a="QUOTA", r=r"^-$")),
    # v4 and past features
    ("xfs-4k-v4-edit-sb-misplaced", dict(r=r"only-bad")),
    ("xfs-4k-v4-edit-sb-morebits", dict(r=r"version=4 & !sb\.versionnum_bit\.morebits", e=True)),
    ("xfs-4k-v4-edit-sb", dict(r=r"version=4", a="SB", e=True)), ("xfs-4k-v4-edit-sb", dict(r=r"features2_words=zero")),
    ("xfs-4k-v4-edit-inode", dict(r=r"(inode\.version=1|dmevmask|flushiter)")),
    ("xfs-512-v4", dict(r=r"blocksize=512")), ("xfs-4k-v4-ci", dict(r=r"version=4.*borg")), ("xfs-4k-ci", dict(r=r"borg")),
    ("xfs-4k-v4-attr1", dict(r=r"!sb\.features2_bit\.attr2")), ("xfs-4k-inode256-v4", dict(r=r"inodesize=256")),
    ("xfs-4k-v4-bits", dict(r=r"version=4.*(dalign|bit\.sector|!sb\.features2_bit\.projid32|features2_bit\.ftype)")),
    ("xfs-4k-v4", dict(r=r"(version=4|dir\.no_ftype)")), ("xfs-4k-v4", dict(a="ACL", r=r"version=4")),
    # features off, other geometries
    ("xfs-4k-no-ftype", dict(r=r"!sb\.incompat\.ftype")), ("xfs-4k-no-metadir", dict(r=r"!sb\.incompat\.metadir")),
    ("xfs-4k-no-reflink", dict(r=r"!sb\.ro_compat\.reflink")),
    ("xfs-4k-upgraded", dict(a="INODE", r=r"incompat\.(bigtime|nrext64)")), ("xfs-4k-no-nrext64", dict(r=r"!inode\.flag2\.nrext64")),
    ("xfs-4k-no-bigtime", dict(r=r"!inode\.flag2\.bigtime")), ("xfs-4k-no-parent", dict(r=r"(symlink\.room=0|symlink\.small_remote|data\.full & inode\.forkoff=0|inode\.forkoff=0|xattr\.form=none)")),
    ("xfs-4k-no-parent", dict(r=r"symlink\.form=local & inode\.forkoff>0")),
    ("xfs-4k-needsrepair", dict(r=r"needsrepair")),
    ("xfs-4k-meta-uuid", dict(r=r"incompat\.meta_uuid")), ("xfs-4k-label12", dict(r=r"label_not_ascii")),
    ("xfs-4k-label12", dict(r=r"(label_bytes=0|imax_pct=0)")), ("xfs-4k-single-ag", dict(r=r"agcount=1$")),
    ("xfs-4k-many-ags", dict(r=r"agcount>=1000")), ("xfs-4k-odd-ag", dict(r=r"!sb\.agblocks_power")), ("xfs-4k-growfs", dict(r=r"secondary_stale")),
    ("xfs-4k-short-ag-grown", dict(r=r"last_ag_blocks<")), ("xfs-4k-short-ag", dict(r=r"(last_ag_short|short_last_ag|last_of_ag)")),
    ("xfs-1k-huge", dict(r=r"(i8count>0|inumber_high|parent_high|startblock_max>=)", e=False)), ("xfs-4k-stripe", dict(r=r"dalign")),
    ("xfs-4k-sector4k", dict(r=r"(sectsize=4096|agfl\.slots=)")), ("xfs-64k-sector32k", dict(r=r"sectsize=32768")),
    ("xfs-64k-blocks", dict(r=r"blocksize=65536")), ("xfs-1k-blocks", dict(r=r"symlink\.extents=2")), ("xfs-1k-blocks", dict(r=r"blocksize=1024")),
    ("xfs-4k-dirblk", dict(r=r"dir(\.dirblk|blk_split|blklog>)")),
    ("xfs-4k-inode1k", dict(r=r"inodesize=1024")), ("xfs-4k-inode2k", dict(r=r"inodesize=2048")),
    # field edits
    ("xfs-4k-edit-sb-shared", dict(r=r"sb\.flags=1")), ("xfs-4k-edit-sb-compat", dict(r=r"features_compat>0")), ("xfs-4k-edit-sb-inprogress", dict(r=r"inprogress")), ("xfs-4k-edit-ro-compat", dict(r=r"unknown_0x10")),
    ("xfs-4k-edit-sb", dict(r=r"(log_incompat|features_log_incompat>0)")), ("xfs-4k-edit-orphans", dict(r=r"unlinked", e=True)),
    ("xfs-4k-edit-sb", dict(r=r"^(sb|agf|agi)\.", e=True)), ("xfs-4k-edit-attr", dict(a="ATTR", e=True)), ("xfs-4k-edit-attr", dict(a="ACL", e=True)),
    ("xfs-4k-edit-dir", dict(a="DIR", e=True)), ("xfs-4k-edit-inode", dict(e=True)),
    ("xfs-4k-edit-attr", dict(r=r"(xattr\.incomplete|acl\.entries=0|xattr\.totsize=4|spare_nonzero)")), ("xfs-4k-edit-attr", dict(a="ACL", r=r"^-$", t=r"nonzero")),
    ("xfs-4k-edit-inode", dict(r=r"(nlink>65535|inode\.type=fifo & inode\.nlink)")),
    # shapes that need many blocks
    ("xfs-4k-attr-dir", dict(r=r"(leaf_full|node_full|levels>=2|dup_run_split|pieces_max|aformat=btree|anextents=32767|free_regions_many|pptr\.form=node|xattr\.hash_dups)", a="ATTR|PPTR")),
    ("xfs-4k-attr-dir", dict(r=r"(node_levels>=2|leaf_blocks=1|dup_run_split|free_full|free_hole|node_root_full|dir\.hole|empty_block|dir\.leaf_full|hash_dups|block_full)")),
    ("xfs-4k-bmap", dict(r=r"(data\.(levels>=3|root_full|max_blocks)|aformat=btree)")), ("xfs-4k-bmap", dict(a="BMAP", r=r"^-$")),
    ("xfs-4k-full-ag", dict(r=r"(full_ag|finobt\.empty_root|fl_empty)")),
    ("xfs-4k-trees", dict(r=r"(levels_max>=2|btreeblks_max|levels_differ|(rmapbt|refcountbt)\.leaf_full|to_ag_end|attr_bmbt)")), ("xfs-4k-trees", dict(a="RMAP", r=r"^-$")),
]

# (area pattern, scenario pattern, reason): cases with no home
LEFT_OUT = [
    ("DIR", r"^Node directory whose da btree has depth 2", "127000 to 254000 names in one folder, as folder blocks have at least 4096 bytes; the attribute tree of xfs-4k-attr-dir has two levels, in the same tree code"),
    ("DIR", r"^Node directory whose da root node holds the maximum entries", "127000 to 254000 names in one folder, as folder blocks have at least 4096 bytes"),
    ("INOBT", r"^inobt with three levels", "465000 inodes, 240 MB of inode blocks; no reader of files meets the third level"),
    ("DIR", r"^Filesystem whose directory block size exceeds its block size", "no valid form: the driver reads past the block, and xfs_repair discards the data"),
    ("DIR", r"^Node directory whose da root node has exactly", "no valid form: the driver returns an error for the names behind it, and xfs_repair rebuilds the folder"),
    ("BMAP", r"both parts of the split field", "a block number of 2^43 needs a volume of 8 PiB or more; the largest VHDX holds 64 TiB"),
    (r"RMAP", r"^rmapbt at the maximum height", "more than about 1 GiB of metadata: the maximum height needs millions of reverse map records"),
    (r"BMAP", r"^bmbt at the maximum height", "more than about 1 GiB of metadata: the maximum height needs a file of billions of extents"),
    (r"ATTR", r"^Attr-fork extent count at the limit", "more than about 1 GiB of data: attribute values of 64 KiB each in 32767 extents and more"),
]
AREAS_NOTE = "no case needs Windows, macOS, DOS or NetBSD as its writer; IRIX forms are made by field edits"


FIXED = {}   # (planned image, case): the `-fixed` image that holds it


def load(catalog):
    cases = [json.loads(x) for x in (catalog / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    cases = [c for c in cases if c.get("status") != "retired"]
    rules = {}
    for line in (CAT / "case-rules.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        cid, rule, _ = (line + "\t").split("\t")[:3]
        rules[cid] = rule
    return cases, rules


def route(case, form):
    """(slug, method) of one form, an alternative of the case's rule."""
    first = form.replace("xfs:", "").replace(" & !inode.internal", "")
    area, text = case["id"].split("-")[1], case["scenario"]
    build = case["build"] if isinstance(case["build"], list) else [case["build"]]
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
        if "-inv-" not in p.name:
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
    (r"blocksize=512\b", "xfs-512-v4"), (r"blocksize=65536", "xfs-64k-blocks"), (r"blocksize=1024", "xfs-1k-blocks"),
    (r"log\.blocks=2097152", "none planned (a 1 GiB log for one number)"),
    (r"data\.levels=4|bno_level_max=3|agfl\.slots=247", "xfs-1k-blocks"), (r"agfl\.slots=1024", "xfs-4k-v4-bits"), (r"agfl\.slots=256", "xfs-4k-v4-attr1"),
    (r"fl_wrapped", "xfs-4k-trees"), (r"fl_full", "none planned (only an edit fills the list)"), (r"acl\.pad_nonzero", "xfs-4k-edit-attr"), (r"root_records=2", "xfs-4k-bmap"),
    (r"size_max=65536", "xfs-4k-log-su"), (r"size_max=131072", "xfs-4k-dirty-dirblk"), (r"head_at_start", "xfs-4k-log-end-dirty"),
    (r"imax_pct=100", "none planned (the largest percentage: only a writer reads it)"), (r"dirblklog=4", "none planned (the size alone: 8 KiB folder blocks show the same)"), (r"unknown_0x80000000", "xfs-4k-edit-ro-compat"),
    (r"label_bytes<12", BASE), (r"!sb\.versionnum_bit\.attr\b", "xfs-4k-v4-log1"), (r"rt\.summary_zero", "xfs-4k-rt-full"), (r"rt\.rmap\.levels_max>=3", "none planned (a third level, by size alone)"),
    (r"form=short & xfs:inode\.version=2", "xfs-4k-v4"), (r"uid=4294967295|setid & xfs:inode\.type=symlink", "xfs-4k-edit-inode"), (r"inode\.number>4294967295", "xfs-1k-huge"),
    (r"field\.abroot", "xfs-4k-dirty-many"), (r"item\.(rui|cui)_rt", "xfs-4k-dirty-rtgroups"),
]


# a variant's value: the fixture that has it, for a case whose home is another
OTHER = {"crc=0": "xfs-4k-v4", "size=512": "xfs-512-v4", "size=1024": "xfs-1k-blocks", "size=65536": "xfs-64k-blocks",
         "finobt=0": "xfs-4k-dirblk-split", "rmapbt=0": "xfs-4k-attr-scattered", "reflink=0": "xfs-4k-no-reflink", "nrext64=0": "xfs-4k-no-nrext64",
         "bigtime=0": "xfs-4k-no-bigtime", "sparse=0": "xfs-4k-ftype-unannounced", "attr=1": "xfs-4k-v4-attr1", "metadir=0": "xfs-4k-no-metadir",
         "parent=0": "xfs-4k-no-parent", "version=1": "xfs-4k-v4-log1", "version=ci": "xfs-4k-ci"}


# forms on which nothing differs for a reader: no design names them, the tally of this image holds them
HELD_BY = {
    "XFS-AG-057": "xfs-4k-kernel-3-10",
    "XFS-INOBT-004": "xfs-4k-v4",
    "XFS-INOBT-006": "xfs-4k-short-ag",
    "XFS-INOBT-007": "xfs-4k-short-ag",
    "XFS-INOBT-008": "xfs-4k-short-ag",
    "XFS-INOBT-010": "xfs-4k-dirblk-split",
    "XFS-INOBT-024": "xfs-4k-ftype-unannounced",
    "XFS-LOG-270": "xfs-4k-rtgroups-meta-uuid",
    "XFS-REFLINK-003": "xfs-4k-edit-leaf-one",
    "XFS-RMAP-002": "xfs-4k-attr-scattered",
    "XFS-RMAP-018": "xfs-4k-edit-inode",
    "XFS-RT-020": "xfs-4k-rtgroups-max",
    "XFS-RT-023": "xfs-4k-rtgroups-odd",
    "XFS-RT-038": "xfs-4k-rtgroups",
    "XFS-RT-048": "xfs-4k-rt-bitmap",
    "XFS-SB-057": "xfs-4k-ftype-unannounced",
}


def needs(case, home):
    out = []
    for v in case.get("variants") or []:
        if v.get("setting") in (None, "None", "mkfs.xfs:-s"):
            continue
        for value in v.get("values") or []:
            other = OTHER.get(str(value))
            if v["setting"] == "mkfs.xfs:-i" and str(value).startswith("size="):
                other = {"size=256": "xfs-4k-inode256-v4", "size=1024": "xfs-4k-inode1k", "size=2048": "xfs-4k-inode2k"}.get(value)
            if v["setting"] == "mkfs.xfs:-n" and str(value).startswith("size="):
                other = "xfs-4k-dirblk"
            if other and other != home and not (value == "crc=0" and "v4" in home):
                out.append(f"{value}: {other}")
    return "; ".join(dict.fromkeys(out)) or "-"


def make(catalog):
    cases, rules = load(catalog)
    rows, out, homes = [], [], collections.defaultdict(list)
    for p in sorted((CAT / "designs").glob("*-fixed.json")):   # written beside a planned image whose other cases xfs_repair passes
        d = json.loads(p.read_text(encoding="utf-8"))
        of = p.stem[:-len("-fixed")]
        FIXTURES[p.stem] = (*FIXTURES[of][:3], f"The forms of `{of}` that xfs_repair changes")
        FIXED.update({(of, c): p.stem for s in d["steps"] for c in s.get("case") or []})
    held = collections.defaultdict(list)
    for p in sorted((CAT / "designs").glob("*.json")):
        if "-inv-" not in p.stem:
            d = json.loads(p.read_text(encoding="utf-8"))
            FIXTURES.setdefault(p.stem, ("see its design", "see its design", str(d["configuration"].get("size", "-")).replace("M", ""), d["purpose"]))
            for c in d.get("shows") or {}:
                held[c].append(p.stem)
    for c in sorted(cases, key=lambda c: c["id"]):
        area = c["id"].split("-")[1]
        why = next((r for a, t, r in LEFT_OUT if re.fullmatch(a, area) and re.search(t, c["scenario"])), None)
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

Written by `.claude/skills/corpus-xfs/scripts/make-plan.py` from `cases.jsonl` and `case-rules.tsv`; run it again after either changes,
and change a placement in its `ROUTES`. Each active case has one home in [fixture-plan.tsv](fixture-plan.tsv) (`id`, `home`, `forms`: the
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
    """The images of the invariants' breaks: the tiers, the rules, the numbers by area."""
    live = [r for r in (json.loads(x) for x in (catalog / "invariants.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()) if r.get("status") != "retired"]
    count = {r["id"]: len(r["break"]) if isinstance(r["break"], list) else 1 for r in live}
    files = [p.stem.rsplit("-", 1)[0] for p in sorted((catalog / "breaks").glob("*.json"))]
    out = ["", "## Invariant breaks", "",
           f"The {len(live)} live invariants have {sum(count.values())} breaks; {sum(f in count for f in files)} have their break file. They come in two tiers, after the valid forms:", "",
           f"1. **One image per invariant, {len(live)}**: the break whose effect a reader can best get wrong: one that Linux refuses or fails on, else one it",
           "   reports, else a silent one. A further break of the same invariant is in this tier too when Linux reacts to it in another way.",
           f"2. **The others, at most {sum(count.values()) - len(live)}**: only their designs, built when they are asked for. The catalog run's harness has applied every one of them.", "",
           "Which break is in tier 1 is decided by what the catalog run saw of each, not by the record's guess.", "",
           "- `catalog/xfs/breaks/<invariant>-<n>.json` is break n of the record, an experiment of `run-break.py` with its own base; `make-designs.py break FILE`",
           "  turns it into the design `xfs-<block size>-inv-<area>-<number>-<n>`, `check-break` says whether it can. No steps are written by hand.",
           "- **No image holds two breaks.** `xfs_repair` gives one verdict for a volume, and a mount one refusal or shutdown: with two breaks, one that",
           "  nobody notices would pass for noticed.",
           "- **Small bases**: the volume and its log as small as the break allows (`size=64m`, `-l size=9m`). Such an image is about 14 MB as VHDX in the",
           "  store, most of it empty blocks, and some kilobytes as published.", "",
           "| Area | Invariants | Breaks | Break files |", "|---|---|---|---|"]
    for area in sorted({r["area"] for r in live}):
        ids = [r["id"] for r in live if r["area"] == area]
        out.append(f"| {area} | {len(ids)} | {sum(count[i] for i in ids)} | {sum(f in ids for f in files)} |")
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
        print("make-plan: up to date" if not old else f"make-plan: out of date: {', '.join(old)}")
        return 1 if old else 0
    for p, t in files.items():
        p.write_text(t, encoding="utf-8", newline="\n")
    print(f"make-plan: {n} fixtures, {placed} cases placed, {out} left out" + (f"; fixtures without a case: {', '.join(unused)}" if unused else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

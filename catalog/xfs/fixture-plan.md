# XFS fixture plan: every case and the fixture that will hold it

Written by `.claude/skills/corpus-xfs/scripts/make-plan.py` from `cases.jsonl` and `case-rules.tsv`; run it again after either changes,
and change a placement in its `ROUTES`. Each active case has one home in [fixture-plan.tsv](fixture-plan.tsv) (`id`, `home`, `forms`: the
other forms of its rule and the fixture that holds each, `needs`: the other settings of its variants and the fixture that has each, `method`, `note`). The designs say
how each image is made.

## Totals

- **191 fixtures**: the base and 190 others; 97 hold a single case.
- **774 cases placed**, **7 left out**, 781 in all. The base holds 220.
- A volume-wide value (the version, a feature, a size, a log state) is one per image, so it makes a fixture of its own; field edits
  share an image within one area where the fields do not overlap.

The base command is the format of `designs/xfs-4k-default.json`: every feature mkfs.xfs 7.3.0 turns on by default, named. Each fixture below
adds its options to it or replaces the values it names (`crc=0` takes every v5 feature away). Sizes are the disk's, in MiB, data and
other device; the images are sparse.

## Fixtures

| Slug | Format (against the base) | Volume state | Disk (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `xfs-4k-default` | (the defaults, every feature named) | clean | 300 | 220 | What the mkfs.xfs 7.3.0 defaults and the driver make: files, extents, B-trees, attributes, ACLs, directories, links, special files, times, flags, shared extents |
| `xfs-4k-plain-forms` | -n parent=0 | clean | 300 | 6 | Plain forms without parent pointers: the largest attribute fork inside an inode, attribute and folder forks in many extents, gaps in a small folder, one file in several folders, a whiteout |
| `xfs-4k-attr-dir` | (defaults) | clean | 300 | 14 | Attribute leaves and trees and large directories at their edges: full leaves, holes, equal hashes, remote values in pieces, B-tree forks of both kinds, node form of two levels, full and missing free blocks |
| `xfs-4k-bmap` | (defaults) | clean | 300 | 5 | Fragmented files: B-trees of three levels, full leaves and roots, both forks as B-trees |
| `xfs-4k-trees` | --unsupported -d agcount=4 -l size=4096b | clean | 300 | 14 | Free space, inode, reverse map and refcount trees of two and more levels, uneven heights, full leaves |
| `xfs-4k-full-ag` | (defaults) | clean | 300 | 2 | An AG with no free block, all inodes used (an empty free inode tree) |
| `xfs-4k-short-ag` | -d size=1000m,agsize=262144000 | clean | 1000 | 7 | A last AG shorter than the others, with free space, inodes and extents at its end |
| `xfs-4k-short-ag-grown` | grown with xfs_growfs by 64 to 4095 blocks | clean | 304 | 1 | A last AG smaller than mkfs makes |
| `xfs-4k-single-ag` | --unsupported -d agcount=1 | clean | 300 | 1 | One AG, no secondary superblock |
| `xfs-4k-many-ags` | --unsupported -l size=2001b -d agsize=16m, 1000 AGs and more | clean | 16384 | 1 | Thousands of AGs of the smallest size (sparse) |
| `xfs-1k-huge` | -b size=1024 -d size=5t,agcount=10 (sparse) | clean | 5242880 | 5 | Inode and block numbers above 32 bits whose low halves are those of other files; an entry with the number 0xffffffff |
| `xfs-1k-huge-edit` | as xfs-1k-huge; field edit | clean (edited) | 5242880 | 1 | A top byte in the eight-byte inode number of an entry |
| `xfs-4k-long-extent` | -d size=20g,agcount=2 (sparse) | clean | 20480 | 1 | An extent of the largest length, preallocated |
| `xfs-4k-odd-ag` | -d agsize=19201b | clean | 301 | 1 | An AG size that is no power of two |
| `xfs-4k-growfs` | grown with xfs_growfs -d | clean | 400 | 1 | Secondary superblocks older than the primary |
| `xfs-4k-stripe` | -d su=64k,sw=4 | clean | 600 | 2 | Stripe unit and width, the root inode's place behind them |
| `xfs-4k-sector4k` | -s size=4096 | clean | 300 | 6 | 4096-byte sectors: AG headers, AGFL slots, log records padded to the sector |
| `xfs-64k-sector32k` | -b size=65536 -s size=32768 | clean | 1024 | 1 | The largest sector size; needs a kernel with large block support (no 64 KiB pages) |
| `xfs-64k-blocks` | -b size=65536; mount with usrquota | clean | 1024 | 1 | 64 KiB blocks: directory, attribute and remote value blocks |
| `xfs-1k-blocks` | -b size=1024 -s size=1024; mount with usrquota; -L of 12 bytes | clean | 300 | 5 | 1 KiB blocks with fragmented free space: free space trees of three levels, a bmbt of four, symlinks and remote values of several blocks and extents, seven dquots a block |
| `xfs-4k-dirblk` | -n size=8192 | clean | 300 | 5 | Directory blocks of two filesystem blocks in block, leaf and node form, one split over extents |
| `xfs-4k-inode256-v4` | -m crc=0 -i size=256 | clean | 300 | 1 | 256-byte inodes (v4 only) |
| `xfs-4k-inode1k` | -i size=1024; one field edit | clean (edited) | 300 | 2 | 1024-byte inodes; an attribute of the largest name and value the short form takes |
| `xfs-4k-inode2k` | -i size=2048 | clean | 300 | 1 | 2048-byte inodes: a large short attribute fork and short directory |
| `xfs-4k-no-metadir` | -m metadir=0,uquota,gquota,pquota | clean | 300 | 2 | The quota inodes in the superblock, no metadata directory |
| `xfs-4k-no-reflink` | -m reflink=0 | clean | 300 | 1 | No refcount tree |
| `xfs-4k-no-nrext64` | -i nrext64=0 | clean | 300 | 2 | Small extent counters |
| `xfs-4k-no-bigtime` | -m bigtime=0 | clean | 300 | 2 | Old timestamps on v3 inodes |
| `xfs-4k-no-parent` | -n parent=0 | clean | 300 | 9 | No parent pointers: symlinks and short forks with their whole room |
| `xfs-4k-upgraded` | made with bigtime=0,nrext64=0, then xfs_admin -O | clean | 300 | 2 | Inodes of both forms beside each other after a feature was turned on |
| `xfs-4k-v5-no-ftype` | -m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 7.3 | clean | 300 | 1 | v5 without file types in directories |
| `xfs-4k-ftype-unannounced` | -m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 4.1 | clean | 300 | 3 | v5 directories with file types that no feature bit announces; a kernel of today refuses it |
| `xfs-4k-edit-orphans-lost` | -n parent=0; field edit | clean (edited) | 300 | 2 | Orphans without a name on the unlinked lists; xfs_repair moves them to lost+found |
| `xfs-4k-edit-leaf-one` | -m rmapbt=0; field edit | clean (edited) | 300 | 2 | An extent tree leaf with one record |
| `xfs-4k-edit-grow-cut` | xfs_growfs, then field edit | clean (edited) | 300 | 1 | Backup superblocks as an interrupted growfs leaves them |
| `xfs-4k-dirty-growfs-rt` | -m metadir=1 -r rtdev=; xfs_growfs -R, then the cut | dirty log | 300+96 | 1 | A grown realtime section that only the log knows |
| `xfs-4k-quota-rt` | -m metadir=1 -r rtdev=; uquota | clean | 300+96 | 1 | Realtime limits, use and timer in a dquot |
| `xfs-4k-quota-never-mounted` | -m uquota; never mounted read-write | clean | 300 | 1 | Quota on, and a quota file without a block |
| `xfs-4k-quota-one-block` | uquota, two low ids | clean | 300 | 1 | A quota file of one block |
| `xfs-4k-edit-quota-edge` | uquota; field edit | clean (edited) | 300 | 2 | The dquot of the highest id |
| `xfs-4k-quota-no-bigtime` | -m bigtime=0; uquota | clean | 300 | 1 | Quota timers in seconds |
| `xfs-4k-no-ftype` | -m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 3.10 | clean | 300 | 1 | v5 inodes with a flush counter, which a kernel of today refuses; no file types in directories |
| `xfs-4k-ftype-moved` | field edits of every superblock | clean (edited) | 300 | 1 | v5 whose file type bit is the v4 one |
| `xfs-4k-meta-uuid` | xfs_admin -U after the format | clean | 300 | 1 | A changed UUID: metadata keeps the old one in sb_meta_uuid |
| `xfs-4k-label12` | -L of 12 bytes, some above 0x7f; -i maxpct=0 | clean | 300 | 3 | A label that fills its field and is not ASCII, no limit on inode space |
| `xfs-4k-needsrepair` | sb NEEDSREPAIR set by xfs_admin -O cut off | clean | 300 | 1 | NEEDSREPAIR: the driver refuses, xfs_repair clears it |
| `xfs-4k-fresh` | (defaults), never mounted read-write | clean | 300 | 5 | A volume as mkfs leaves it: the first log record, never used inodes, lsn 0 |
| `xfs-4k-ci` | -n version=ci | clean | 300 | 4 | ASCII case-insensitive names on v5: block, leaf and node form, bytes above 0x7f, parent pointers |
| `xfs-4k-v4` | -m crc=0 -l size=854b -n ftype=0 -i size=512 | clean | 300 | 23 | Version 4: every structure without checksums, v2 inodes, directory entries without a type |
| `xfs-4k-v4-bits` | -m crc=0 -n ftype=1 -i align=1,projid32bit=0,attr=2 -l lazy-count=0 -d su=64k,sw=2 -s size=4096 | clean | 600 | 4 | Version 4 feature bits that are off in xfs-4k-v4 |
| `xfs-512-v4` | -m crc=0 -b size=512; mount with usrquota | clean | 300 | 5 | 512-byte blocks: the smallest tree and attribute blocks, symlinks of two blocks |
| `xfs-4k-v4-ci` | -m crc=0 -n version=ci | clean | 300 | 1 | Case-insensitive names on v4 (the BORG bit) |
| `xfs-4k-v4-rt` | -m crc=0 -r rtdev=,extsize=4096; field edit of a link's size | clean (edited) | 300+64 | 3 | Version 4 with a realtime device: an extent tree of a realtime file, and links with bytes that a careless reader takes for more |
| `xfs-4k-v4-attr1` | -m crc=0 -s size=1024 -i attr=1 | clean | 300 | 3 | The fixed attribute fork offset |
| `xfs-4k-v4-log1` | -m crc=0 -l version=1 | clean | 300 | 4 | Version 1 log records; no attribute, so the version bit stays clear |
| `xfs-4k-v4-quota` | -m crc=0; mount with prjquota | clean | 300 | 2 | v4 project quota alone: the slot it shares with group quota, and its flag bits |
| `xfs-4k-v4-quota-group` | -m crc=0; mount with usrquota,grpquota | clean | 300 | 2 | v4 user and group quota: dquot blocks without a checksum |
| `xfs-4k-v4-edit-sb` | -m crc=0; field edit | clean (edited) | 300 | 1 | sb_features2 without its copy in sb_bad_features2, the quota bit |
| `xfs-4k-v4-edit-sb-misplaced` | -m crc=0 -n ftype=0 -i projid32bit=0 -l lazy-count=0; field edit | clean (edited) | 300 | 1 | The features2 bits in sb_bad_features2 alone |
| `xfs-4k-v4-edit-sb-morebits` | -m crc=0 -n ftype=0; field edit | clean (edited) | 300 | 1 | sb_features2 that MOREBITS does not announce |
| `xfs-4k-v4-edit-inode` | -m crc=0; field edits | clean (edited) | 300 | 3 | v4 inodes with v1 cores, DMAPI fields, flush counters |
| `xfs-4k-xfsprogs-1-3-0` | mkfs.xfs of xfsprogs 1.3.0 -d unwritten=0, written by Linux 2.6.12 | clean | 300 | 1 | The past format without unwritten extents, attr2 and lazy counters |
| `xfs-4k-kernel-2-6-12` | -m crc=0 with xfsprogs 1.3.0, written by Linux 2.6.12 | clean | 300 | 2 | Version 1 inodes written by a driver of their time |
| `xfs-4k-kernel-3-10` | -m crc=1 with xfsprogs 3.2.4, written by Linux 3.10 | clean | 300 | 1 | The AGFL ring of 118 slots, wrapped; inode chunks logged as buffers. Its inodes hold a flush counter that a kernel of today refuses |
| `xfs-4k-kernel-4-1` | -m crc=1 with xfsprogs 3.2.4, written by Linux 4.1 | clean | 300 | 1 | Remote value blocks with an lsn |
| `xfs-4k-quota` | -m metadir=1; mounts with uquota,gquota,pquota | clean | 300 | 22 | Dquots of the three types in the metadata directory: limits, timers, holes, large ids |
| `xfs-4k-quota-user` | -m metadir=0; mount with usrquota | clean | 300 | 1 | User quota alone, enforced |
| `xfs-4k-quota-noenforce` | -m metadir=0; mount with uqnoenforce | clean | 300 | 1 | User quota counted, not enforced |
| `xfs-4k-quota-group` | -m metadir=0; mount with grpquota | clean | 300 | 1 | Group quota alone |
| `xfs-4k-quota-project` | -m metadir=0; mount with prjquota | clean | 300 | 2 | Project quota alone |
| `xfs-4k-quota-off` | -m metadir=0; quota, then a mount without | clean | 300 | 1 | Quota inodes left behind with the flags cleared |
| `xfs-4k-quota-unchecked` | -m metadir=0; quota flags without the checked bit | clean (edited) | 300 | 1 | A quota file that is due for a quotacheck |
| `xfs-4k-quota-btree` | -m metadir=0; many ids far apart | clean | 300 | 2 | Quota files as B-trees of two and three levels |
| `xfs-4k-quota-bigtime` | bigtime added with xfs_admin after quota was used | clean | 300 | 1 | Timers of both forms |
| `xfs-4k-edit-quota` | -m metadir=0; field edits of dquots | clean (edited) | 300 | 4 | Counters, timers, warnings and padding at their limits |
| `xfs-4k-edit-quota-hole` | -m metadir=0; field edit of the quota file's extents | clean (edited) | 300 | 1 | A quota file without its first block, so without a root dquot |
| `xfs-4k-edit-quota-v4bits-project` | -m metadir=0; field edit of sb_qflags | clean (edited) | 300 | 1 | The v4 project quota bits on a v5 volume |
| `xfs-4k-edit-quota-v4bits-group` | -m metadir=0; field edit of sb_qflags | clean (edited) | 300 | 1 | The v4 group quota bits on a v5 volume |
| `xfs-4k-rt` | -m metadir=0 -r rtdev=,extsize=4096 | clean | 300+64 | 6 | The realtime device without groups: bitmap and summary files without headers |
| `xfs-4k-rt-ext28k` | -m metadir=0 -r rtdev=,extsize=28k, a size that is no multiple | clean | 300+64 | 4 | Realtime extents of seven blocks, a tail that no extent uses |
| `xfs-4k-rt-full` | -m metadir=0,rmapbt=0,reflink=0 -r rtdev=,extsize=1g | clean | 300+4096 | 2 | A realtime device of four extents of 1 GiB, the largest size, without a free one |
| `xfs-4k-rt-bitmap` | -m metadir=0 -r rtdev=, 160000 extents | clean | 300+640 | 5 | A bitmap of several blocks, free runs over word and block boundaries, one bitmap full |
| `xfs-4k-rtgroups` | -m metadir=1,rmapbt=1,reflink=1 -r rtdev=,rgsize=16m | clean | 300+72 | 31 | Realtime groups: superblock, bitmap and summary with headers, reverse map and refcount trees, a short last group |
| `xfs-4k-rtgroups-many` | -m metadir=1 -r rtdev=, 200 groups | clean | 300+3200 | 1 | A realtime metadata directory in block form |
| `xfs-4k-rtgroups-min` | -m metadir=1 -r rtdev=,size=64k,rgsize=8k | clean | 300+1 | 1 | Realtime groups of two extents |
| `xfs-4k-rtgroups-max` | -m metadir=1 -r rtdev=,rgsize=8796093018112 | clean | 1500+64 | 2 | A realtime group size of 2^31-1 blocks: a bitmap of 259 MiB on the data device, which must leave every AG room |
| `xfs-4k-rtgroups-count` | -m metadir=1 -r rtdev=,rgsize=8k; field edits | clean (edited) | 300+1 | 1 | sb_rgcount at its largest |
| `xfs-4k-rtgroups-meta-uuid` | -m metadir=1 -r rtdev=; xfs_admin -U | clean | 300+64 | 2 | The realtime superblock after a UUID change |
| `xfs-4k-rt-edit` | -r rtdev=; field edits | clean (edited) | 300+64 | 2 | A free extent counter that is off, a directory hint that is no multiple of the realtime extent |
| `xfs-4k-zoned` | -r zoned=1,rtdev= on an ordinary disk | clean | 300+1280 | 7 | A zoned realtime device: groups as zones, no bitmap, used block counters, zone gaps off |
| `xfs-4k-zoned-gaps-bit` | xfs-4k-zoned with 16 zones, then the ZONE_GAPS bit set in every superblock | clean | 300+256 | 1 | The bit for gaps on zones that have none |
| `xfs-4k-zoned-gaps` | -r rtdev= on a null_blk with zone capacity below its size, in the VM, then copied to an ordinary disk | clean | 300+256 | 1 | Zones with a gap |
| `xfs-4k-zoned-internal` | -r zoned=1 on one device | clean | 1600 | 4 | The realtime section behind the data section of one device; five groups |
| `xfs-4k-zoned-reset` | -r zoned=1 | clean (edited) | 300 | 1 | A full zone whose counter of used blocks is 0: the mount finishes the reset |
| `xfs-4k-extlog` | -l logdev=,size=64m -r rtdev= | clean | 300+64+64 | 2 | A log on its own device, beside a realtime device |
| `xfs-4k-log-su` | -l su=64k | clean | 300 | 2 | Records padded to a log stripe unit |
| `xfs-4k-log-su256k` | -l su=256k | clean | 300 | 1 | The largest log stripe unit |
| `xfs-4k-log-ag0` | -l agnum=0 | clean | 300 | 1 | The log at the start of the volume |
| `xfs-4k-log-min` | --unsupported -d agcount=1 -l size=2001b, 16 MiB | clean | 16 | 2 | The smallest volume, with the smallest log mkfs takes for the default features |
| `xfs-4k-log-max` | --unsupported -l size=2038m -d agcount=1 (sparse) | clean | 4096 | 1 | The largest log (almost all zero) |
| `xfs-4k-log-sizes` | mount with logbsize=16k | clean | 300 | 1 | Records of the smallest buffer size |
| `xfs-4k-log-end` | a log written round once; the last mount's unmount record ends the ring | clean | 300 | 1 | Head at the wrap point of a clean log full of older cycles |
| `xfs-4k-log-end-dirty` | the same, two blocks before the end; $EDIT log-append | dirty log (edited) | 300 | 1 | The last record ends at the last block, and no unmount record follows |
| `xfs-4k-log-old-mkfs` | mkfs.xfs 3.2.4 -l su=64k | clean | 300 | 1 | An unmount record longer than its h_size |
| `xfs-4k-log-zeroed` | $EDIT log-zero | clean (edited) | 300 | 1 | A log of zeros |
| `xfs-4k-log-edit-crc` | field edit of the clean log's unmount record | clean (edited) | 300 | 1 | A wrong checksum that is not zero |
| `xfs-4k-log-edit` | field edits of the clean log's unmount record | clean (edited) | 300 | 1 | A wrong checksum, other formats, reserved bytes |
| `xfs-4k-log-irix` | field edits of the clean log's unmount record | clean (edited) | 300 | 1 | A header without a UUID and format |
| `xfs-4k-log-cycle-max` | field edits: every cycle number near 0xffffffff | clean (edited) | 300 | 1 | The cycle number at its largest |
| `xfs-4k-dirty` | fsync, then the VM is cut off | dirty log | 300 | 25 | A small dirty log: buffers of the common types, inodes, inode creation |
| `xfs-4k-dirty-regions` | -n size=65536,parent=0 | dirty log | 300 | 1 | One checkpoint over several records with a folder block of 64 KiB in 257 regions |
| `xfs-4k-dirty-many` | many transactions, then the cut | dirty log | 300 | 25 | Checkpoints over several records, relogged and cancelled buffers, large directories and attributes in the log |
| `xfs-4k-dirty-wrapped` | --unsupported -l size=2001b; many transactions, then the cut | dirty log | 300 | 5 | A dirty log over the end of the ring, a record over the end |
| `xfs-4k-dirty-one-cycle` | --unsupported -l size=2001b; the cut where the last record ends the ring | dirty log | 300 | 1 | A dirty log whose first and last block carry one cycle |
| `xfs-4k-dirty-256k` | mount with logbsize=256k, large checkpoints | dirty log | 300 | 3 | Records with extended headers, at the largest size |
| `xfs-4k-dirty-reserved` | mount with logbsize=256k; field edit | dirty log (edited) | 300 | 1 | A record with extended headers whose reserved bytes are not zero |
| `xfs-4k-dirty-dirblk` | -n size=65536; mount with logbsize=128k; the cut after directory changes | dirty log | 300 | 1 | Buffer items of more than one bitmap word, in records of 128 KiB |
| `xfs-4k-dirty-split` | -n size=65536; mount with logbsize=16k; the cut after directory changes | dirty log | 300 | 2 | A 64 KiB directory block as one region over more than two records |
| `xfs-4k-dirty-quotaoff` | -m crc=0 -n ftype=0, written by Linux 3.10; mount with uquota; xfs_quota off, then the cut | dirty log | 300 | 1 | Quotaoff items: no driver of today writes them |
| `xfs-4k-dirty-extlog` | -l logdev=; the cut | dirty log | 300+64 | 1 | A dirty log on its own device |
| `xfs-4k-dirty-v4` | -m crc=0; the cut | dirty log | 300 | 1 | Records without checksums, v2 inodes, inode chunks logged as buffers |
| `xfs-4k-dirty-quota` | mount with uquota,gquota,pquota; the cut | dirty log | 300 | 9 | Dquot items and quota file buffers |
| `xfs-4k-dirty-meta-uuid` | xfs_admin -U, then the cut | dirty log | 300 | 3 | Record headers with the new UUID, metadata with the old one; one checkpoint in one record |
| `xfs-4k-dirty-growfs` | xfs_growfs, then the cut | dirty log | 400 | 1 | A grown volume whose new AG count is in the log alone |
| `xfs-4k-dirty-orphans` | open unlinked files; the cut | dirty log | 300 | 4 | Inodes on the unlinked lists |
| `xfs-4k-dirty-cow` | a copy-on-write cut before its remap | dirty log | 300 | 3 | CoW staging records left behind |
| `xfs-4k-dirty-rt` | -m metadir=0 -r rtdev=; the cut | dirty log | 300+64 | 2 | Bitmap and summary buffers without headers |
| `xfs-4k-dirty-rtgroups` | -m metadir=1,rmapbt=1,reflink=1 -r rtdev=; the cut | dirty log | 300+64 | 7 | Realtime items and buffers with headers |
| `xfs-4k-dirty-intents` | a debugger break between an intent and its done item | dirty log | 300 | 2 | Unfinished intents the driver left: extent free, reverse map, refcount, block map, attribute, exchange |
| `xfs-4k-dirty-old-kernel` | -m crc=1, Linux 3.10; the cut | dirty log | 300 | 2 | Items older drivers wrote: inode chunks as buffers, old transaction types |
| `xfs-4k-dirty-32bit` | records in the 32-bit layout, $EDIT log-append | dirty log (edited) | 300 | 2 | Items with the sizes of a 32-bit kernel |
| `xfs-4k-log-append` | $EDIT log-append | dirty log (edited) | 300 | 7 | One transaction with unusual ops: reserved bytes, ops of other transactions, odd flags |
| `xfs-4k-log-append-empty` | $EDIT log-append | dirty log (edited) | 300 | 1 | A log whose only transaction has no item |
| `xfs-4k-log-append-minimal` | $EDIT log-append | dirty log (edited) | 300 | 1 | A log whose only transaction has one quotaoff item |
| `xfs-4k-v4-log-append` | -m crc=0; $EDIT log-append | dirty log (edited) | 300 | 1 | v2 inode items against the flush counter of the inode on the disk |
| `xfs-4k-log-append-done` | $EDIT log-append | dirty log (edited) | 300 | 7 | Intents with their done item, a done item alone: recovery has nothing to finish |
| `xfs-4k-log-append-efi` | $EDIT log-append | dirty log (edited) | 300 | 4 | Extent free intents that recovery finishes, of one extent and many |
| `xfs-4k-log-append-maps` | $EDIT log-append | dirty log (edited) | 300 | 12 | Reverse map, refcount, block map and exchange intents that recovery finishes |
| `xfs-4k-log-append-efi-none` | $EDIT log-append | dirty log (edited) | 300 | 1 | An extent free intent without an extent |
| `xfs-4k-log-append-xattrs` | sb LOG_XATTRS set, $EDIT log-append | dirty log (edited) | 300 | 6 | Logged attribute operations |
| `xfs-4k-dirblk-split` | --unsupported -m finobt=0,rmapbt=0,reflink=0 -n size=8192 | clean | 128 | 2 | A folder block in two extents that do not touch |
| `xfs-4k-dirty-swapext` | --unsupported -m rmapbt=0 | dirty log | 128 | 1 | Two files that exchanged their extent trees just before the crash |
| `xfs-4k-log-append-rmt` | $EDIT log-append | dirty log (edited) | 300 | 1 | A change to a block that holds an attribute's value |
| `xfs-4k-log-append-unmount` | $EDIT log-append | dirty log (edited) | 300 | 1 | An unmount op between those of a transaction |
| `xfs-4k-log-append-untyped` | $EDIT log-append | dirty log (edited) | 300 | 1 | A buffer item of a type that does not exist |
| `xfs-4k-log-append-items` | $EDIT log-append | dirty log (edited) | 300 | 6 | Buffer and inode items against a newer block on the disk, unknown types, reserved fields |
| `xfs-4k-log-append-uuid` | $EDIT log-append | dirty log (edited) | 300 | 1 | A buffer item against a newer block that carries another UUID |
| `xfs-4k-log-torn` | a dirty log with the last record damaged | dirty log (edited) | 300 | 2 | A torn write at the head |
| `xfs-4k-log-torn-only` | a clean log with one damaged record behind it | clean log (edited) | 300 | 1 | A torn write that leaves nothing to replay |
| `xfs-4k-log-torn-tail` | a dirty log with the tail record damaged | dirty log (edited) | 300 | 1 | An overwritten tail |
| `xfs-4k-log-hole` | a dirty wrapped log with a hole | dirty log (edited) | 300 | 1 | A record that was never written between others |
| `xfs-4k-log-crc-pad` | a dirty log with checksums over the other header size | dirty log (edited) | 300 | 1 | The checksum an older 32-bit writer computed |
| `xfs-4k-edit-sb` | field edits, several fields that do not overlap | clean (edited) | 300 | 3 | Reserved and unused superblock and AG header fields, the LOG_XATTRS bit on a clean log |
| `xfs-4k-edit-sb-shared` | field edit | clean (edited) | 300 | 1 | sb_flags: a read-only volume |
| `xfs-4k-edit-sb-inprogress` | field edit | clean (edited) | 300 | 1 | sb_inprogress left set |
| `xfs-4k-edit-ro-compat` | field edit | clean (edited) | 300 | 1 | An unknown ro_compat bit: read-only mounts alone |
| `xfs-4k-edit-attr` | field edits | clean (edited) | 300 | 8 | Attribute forms no writer of today leaves |
| `xfs-4k-edit-dir` | field edits | clean (edited) | 300 | 1 | Directory forms no writer of today leaves |
| `xfs-4k-edit-inode` | field edits | clean (edited) | 300 | 5 | Inode fields at their limits |
| `xfs-4k-edit-orphans` | field edits of the AGI and inodes | clean (edited) | 300 | 1 | Unlinked lists on a clean volume |
| `xfs-4k-edit-attr-fixed` | field edits | clean (edited) | 300 | 3 | The forms of `xfs-4k-edit-attr` that xfs_repair changes |
| `xfs-4k-edit-inode-fixed` | field edits | clean (edited) | 300 | 1 | The forms of `xfs-4k-edit-inode` that xfs_repair changes |
| `xfs-4k-edit-quota-fixed` | -m metadir=0; field edits of dquots | clean (edited) | 300 | 1 | The forms of `xfs-4k-edit-quota` that xfs_repair changes |
| `xfs-4k-v4-edit-sb-fixed` | -m crc=0; field edit | clean (edited) | 300 | 1 | The forms of `xfs-4k-v4-edit-sb` that xfs_repair changes |
| `xfs-4k-attr-255` | see its design | see its design | 300 | 1 | 255 attributes in the inode, the most that the one-byte count holds. |
| `xfs-4k-attr-scattered` | see its design | see its design | 128 | 2 | An attribute value of three blocks that lie apart, on a volume whose free blocks are all single. |
| `xfs-4k-ci-twins` | see its design | see its design | 300 | 1 | A volume without case in its names (ASCII), with a folder that holds both a and A. |
| `xfs-4k-dir-empty-block` | see its design | see its design | 300 | 1 | A folder with a data block in its middle that holds no entry: one unused region, as a removal leaves it that has no space to free the block. |
| `xfs-4k-dir-large` | see its design | see its design | 300 | 3 | Large folders in the form with a tree: holes between the data blocks, a data fork with extents in the inode and as a B-tree, a full block of free counts, a missing one. Without parent pointers, so that thousands of names can link to one small file. |
| `xfs-4k-dirty-big-counts` | see its design | see its design | 300 | 1 | A dirty log with an inode in the large extent counters (nrext64): a file of two extents, whose data and mode only the log holds. The older counters' places say 0. |
| `xfs-4k-dirty-small-fields` | see its design | see its design | 300 | 3 | A dirty log with inodes in the older fields: times in seconds and nanoseconds, small extent counters; and the extent list and the tree root of a file as the log holds them. |
| `xfs-4k-dirty-small-record` | see its design | see its design | 300 | 2 | A small dirty log written with 64 KiB log buffers: every record has two header blocks, though its data would do with one. |
| `xfs-4k-dirty-v4-log1` | see its design | see its design | 300 | 2 | A version 4 volume with a dirty version 1 log: records of one header block that are not filled up to 512 bytes, and a new chunk of inodes logged as buffers. |
| `xfs-4k-edit-late` | see its design | see its design | 300 | 3 | Three forms made by a field edit on a volume without reverse map and parent pointers: a device number with bits that Linux drops, two attributes of one name of which one is unfinished, and an extent whose end passes block 2^54. |
| `xfs-4k-leftovers` | see its design | see its design | 300 | 5 | What the driver leaves behind the live part of an inode: a removed attribute, an old extent record, the end of an older link target. Also a file with data at 16 TiB, and two names that differ only by case. |
| `xfs-4k-log-append-reuse` | see its design | see its design | 300 | 2 | A dirty log with a logged block that was freed and is a file's data now, and with a pending intent that maps an unwritten extent. |
| `xfs-4k-log-append-rt` | see its design | see its design | 300 | 4 | A dirty log with items for realtime files on a volume with realtime groups: intents that are done, a change of an extent map and an exchange of two files that are open. |
| `xfs-4k-lost-found-file` | see its design | see its design | 300 | 1 | A root folder with a regular file named lost+found. |
| `xfs-4k-many-links` | see its design | see its design | 300 | 4 | A file with 65536 names, one more than 16 bits hold, and an access list of the most entries that a value of 65536 bytes takes; the log is the smallest that mkfs.xfs takes for the volume. |
| `xfs-4k-quota-defaults` | see its design | see its design | 300 | 2 | Limits on user 0, which are the default for all users, and a file that keeps the mark of shared blocks after its copy was removed. |
| `xfs-4k-quota-removed` | see its design | see its design | 300 | 1 | User quota on with a quota file of no block: its records were removed. |
| `xfs-4k-rt-split-extent` | see its design | see its design | 300 | 1 | A realtime file cut down inside its last realtime extent of 64 KiB: one written record and one unwritten record behind the end share the extent. |
| `xfs-4k-rtgroups-odd` | see its design | see its design | 300 | 3 | Three realtime groups of 12288 blocks, which is no power of two, with file data in a group above 0; and a realtime file whose attributes lie in blocks of the data device. |
| `xfs-4k-short-volume` | see its design | see its design | 133 | 1 | A file system shorter than its image: mkfs.xfs left out a last group below 16 MiB, so 5 MiB behind the file system belong to no group. |
| `xfs-4k-sunit-moved` | see its design | see its design | 600 | 1 | The stripe unit changed by a mount option of Linux 4.1 after the format: the root folder is not where a computation from the superblock puts it. |
| `xfs-4k-v4-log2-admin` | see its design | see its design | 300 | 1 | A version 4 volume moved to log version 2 by xfs_admin and not mounted since: the log still holds version 1 records. |
| `xfs-4k-v4-no-attr-bit` | see its design | see its design | 300 | 1 | A version 4 volume whose attribute bit is clear although a file has an attribute. |
| `xfs-1k-bmap` | see its design | see its design | 300 | 0 | A fragmented file on 1 KiB blocks: an extent tree of three levels. |
| `xfs-2k-quota` | see its design | see its design | 300 | 0 | User quota on 2 KiB blocks: 15 dquots in a block, with users on both sides of the boundary. |
| `xfs-4k-edit-orphan-fifo` | see its design | see its design | 300 | 0 | A FIFO with a link count of 0 that still has its name, on an unlinked list of an allocation group, on a volume with a clean log. |
| `xfs-4k-v4-quota-group-only` | see its design | see its design | 300 | 0 | Version 4 group quota alone: the flag bits 0x10 and 0x20 are those of the groups, and sb_gquotino is their file. |

## Left out

- XFS-ATTR-059: more than about 1 GiB of data: attribute values of 64 KiB each in 32767 extents and more.
- XFS-BMAP-019: more than about 1 GiB of metadata: the maximum height needs a file of billions of extents.
- XFS-BMAP-034: a block number of 2^43 needs a volume of 8 PiB or more; the largest VHDX holds 64 TiB.
- XFS-DIR-033: 127000 to 254000 names in one folder, as folder blocks have at least 4096 bytes; the attribute tree of xfs-4k-attr-dir has two levels, in the same tree code.
- XFS-DIR-106: 127000 to 254000 names in one folder, as folder blocks have at least 4096 bytes.
- XFS-INOBT-030: 465000 inodes, 240 MB of inode blocks; no reader of files meets the third level.
- XFS-RMAP-006: more than about 1 GiB of metadata: the maximum height needs millions of reverse map records.
- By writer: no case needs Windows, macOS, DOS or NetBSD as its writer; IRIX forms are made by field edits.

## Cases by fixture

- `xfs-4k-default`: ACL-001, ACL-002, ACL-003, ACL-004, ACL-006, ACL-009, AG-001, AG-005, AG-008, AG-011, AG-012, AG-013, AG-014, AG-018, AG-058, ALLOC-003, ALLOC-015, ALLOC-018, ATTR-003, ATTR-004, ATTR-005, ATTR-008, ATTR-009, ATTR-010, ATTR-011, ATTR-012, ATTR-013, ATTR-017, ATTR-018, ATTR-019, ATTR-020, ATTR-021, ATTR-022, ATTR-024, ATTR-029, ATTR-031, ATTR-036, ATTR-037, ATTR-038, ATTR-043, ATTR-044, ATTR-045, ATTR-072, ATTR-073, BMAP-001, BMAP-002, BMAP-003, BMAP-004, BMAP-005, BMAP-006, BMAP-007, BMAP-010, BMAP-012, BMAP-015, BMAP-016, BMAP-017, BMAP-020, BMAP-022, BMAP-024, BMAP-027, BMAP-028, BMAP-033, DIR-001, DIR-003, DIR-006, DIR-009, DIR-010, DIR-013, DIR-015, DIR-016, DIR-017, DIR-018, DIR-023, DIR-025, DIR-027, DIR-029, DIR-031, DIR-034, DIR-038, DIR-039, DIR-042, DIR-044, DIR-045, DIR-046, DIR-048, DIR-072, DIR-094, DIR-096, DIR-108, DIR-112, INOBT-002, INOBT-009, INOBT-011, INODE-002, INODE-004, INODE-005, INODE-006, INODE-007, INODE-009, INODE-010, INODE-011, INODE-013, INODE-015, INODE-016, INODE-017, INODE-018, INODE-019, INODE-022, INODE-025, INODE-026, INODE-029, INODE-033, INODE-035, INODE-036, INODE-037, INODE-038, INODE-039, INODE-041, INODE-042, INODE-043, INODE-044, INODE-045, INODE-046, INODE-047, INODE-049, INODE-050, INODE-057, INODE-058, INODE-059, INODE-075, INODE-076, INODE-083, LOG-001, LOG-008, LOG-013, LOG-035, LOG-038, LOG-105, LOG-112, LOG-114, METADIR-001, METADIR-004, METADIR-008, METADIR-009, METADIR-012, METADIR-020, METADIR-028, PPTR-001, PPTR-002, PPTR-003, PPTR-004, PPTR-005, PPTR-006, PPTR-014, PPTR-016, PPTR-018, QUOTA-001, REFLINK-001, REFLINK-004, REFLINK-006, REFLINK-007, REFLINK-011, REFLINK-012, REFLINK-013, REFLINK-014, REFLINK-015, REFLINK-017, REFLINK-032, REFLINK-033, REFLINK-039, RMAP-001, RMAP-005, RMAP-007, RMAP-008, RMAP-009, RMAP-010, RMAP-011, RMAP-013, RMAP-014, RMAP-015, RMAP-016, RMAP-017, RMAP-019, RMAP-020, RMAP-035, RT-001, SB-002, SB-018, SB-019, SB-020, SB-022, SB-023, SB-025, SB-027, SB-028, SB-029, SB-030, SB-038, SB-040, SB-044, SB-052, SB-060, SB-067, SB-069, SPECIAL-001, SPECIAL-002, SPECIAL-003, SPECIAL-004, SPECIAL-005, SPECIAL-006, SPECIAL-007, SPECIAL-008, SPECIAL-009, SPECIAL-010, SYMLINK-001, SYMLINK-004, SYMLINK-005, SYMLINK-008, SYMLINK-009, SYMLINK-017
- `xfs-4k-plain-forms`: ATTR-007, ATTR-058, DIR-008, DIR-037, DIR-047, SPECIAL-016
- `xfs-4k-attr-dir`: ATTR-026, ATTR-027, ATTR-033, ATTR-034, ATTR-068, ATTR-069, DIR-019, DIR-020, DIR-028, DIR-032, DIR-035, DIR-080, DIR-103, PPTR-017
- `xfs-4k-bmap`: BMAP-018, BMAP-035, BMAP-036, BMAP-038, BMAP-039
- `xfs-4k-trees`: AG-006, AG-035, ALLOC-004, ALLOC-007, ALLOC-008, ALLOC-014, ALLOC-020, INOBT-003, REFLINK-005, REFLINK-036, REFLINK-037, RMAP-004, RMAP-034, RMAP-037
- `xfs-4k-full-ag`: AG-009, INOBT-029
- `xfs-4k-short-ag`: AG-002, ALLOC-006, INOBT-006, INOBT-007, INOBT-008, INOBT-012, RMAP-024
- `xfs-4k-short-ag-grown`: AG-003
- `xfs-4k-single-ag`: AG-033
- `xfs-4k-many-ags`: AG-032
- `xfs-1k-huge`: DIR-004, DIR-005, DIR-043, DIR-113, PPTR-020
- `xfs-1k-huge-edit`: DIR-120
- `xfs-4k-long-extent`: BMAP-008
- `xfs-4k-odd-ag`: AG-036
- `xfs-4k-growfs`: SB-074
- `xfs-4k-stripe`: INOBT-028, SB-053
- `xfs-4k-sector4k`: AG-004, AG-019, LOG-003, LOG-135, SB-041, SB-063
- `xfs-64k-sector32k`: SB-042
- `xfs-64k-blocks`: SB-039
- `xfs-1k-blocks`: ATTR-063, SB-037, SYMLINK-006, SYMLINK-016, SYMLINK-018
- `xfs-4k-dirblk`: DIR-021, DIR-022, DIR-100, DIR-102, SB-054
- `xfs-4k-inode256-v4`: SB-043
- `xfs-4k-inode1k`: ATTR-006, INODE-023
- `xfs-4k-inode2k`: SB-046
- `xfs-4k-no-metadir`: METADIR-002, SB-071
- `xfs-4k-no-reflink`: REFLINK-002
- `xfs-4k-no-nrext64`: BMAP-025, INODE-024
- `xfs-4k-no-bigtime`: INODE-027, INODE-028
- `xfs-4k-no-parent`: ATTR-001, BMAP-011, BMAP-013, DIR-007, INODE-021, METADIR-022, SYMLINK-002, SYMLINK-010, SYMLINK-020
- `xfs-4k-upgraded`: INODE-079, INODE-084
- `xfs-4k-v5-no-ftype`: SB-101
- `xfs-4k-ftype-unannounced`: DIR-121, INOBT-024, SB-057
- `xfs-4k-edit-orphans-lost`: AG-015, AG-034
- `xfs-4k-edit-leaf-one`: BMAP-081, REFLINK-003
- `xfs-4k-edit-grow-cut`: SB-103
- `xfs-4k-dirty-growfs-rt`: LOG-265
- `xfs-4k-quota-rt`: QUOTA-027
- `xfs-4k-quota-never-mounted`: METADIR-035
- `xfs-4k-quota-one-block`: QUOTA-015
- `xfs-4k-edit-quota-edge`: QUOTA-024, QUOTA-055
- `xfs-4k-quota-no-bigtime`: QUOTA-031
- `xfs-4k-no-ftype`: INODE-085
- `xfs-4k-ftype-moved`: SB-102
- `xfs-4k-meta-uuid`: SB-035
- `xfs-4k-label12`: SB-048, SB-051, SB-076
- `xfs-4k-needsrepair`: SB-026
- `xfs-4k-fresh`: INODE-052, LOG-039, LOG-116, RMAP-003, SB-058
- `xfs-4k-ci`: DIR-040, DIR-041, DIR-104, PPTR-021
- `xfs-4k-v4`: ACL-005, AG-016, AG-017, ALLOC-001, ALLOC-002, ATTR-016, ATTR-035, BMAP-014, DIR-002, DIR-014, DIR-024, DIR-030, INOBT-001, INOBT-004, INODE-001, INODE-051, LOG-036, QUOTA-012, SB-001, SB-004, SB-006, SB-016, SYMLINK-003
- `xfs-4k-v4-bits`: SB-007, SB-009, SB-014, SB-015
- `xfs-512-v4`: ALLOC-021, ATTR-028, ATTR-032, SB-036, SYMLINK-007
- `xfs-4k-v4-ci`: SB-010
- `xfs-4k-v4-rt`: BMAP-085, INODE-086, SYMLINK-022
- `xfs-4k-v4-attr1`: ATTR-066, SB-012, SB-013
- `xfs-4k-v4-log1`: LOG-032, LOG-110, SB-003, SB-008
- `xfs-4k-v4-quota`: QUOTA-006, QUOTA-014
- `xfs-4k-v4-quota-group`: QUOTA-013, QUOTA-039
- `xfs-4k-v4-edit-sb`: SB-065
- `xfs-4k-v4-edit-sb-misplaced`: SB-081
- `xfs-4k-v4-edit-sb-morebits`: SB-066
- `xfs-4k-v4-edit-inode`: INODE-053, INODE-056, METADIR-029
- `xfs-4k-xfsprogs-1-3-0`: BMAP-080
- `xfs-4k-kernel-2-6-12`: INODE-003, SB-011
- `xfs-4k-kernel-3-10`: AG-057
- `xfs-4k-kernel-4-1`: ATTR-094
- `xfs-4k-quota`: METADIR-003, METADIR-007, METADIR-013, METADIR-014, METADIR-015, QUOTA-008, QUOTA-016, QUOTA-018, QUOTA-019, QUOTA-020, QUOTA-021, QUOTA-022, QUOTA-025, QUOTA-026, QUOTA-030, QUOTA-035, QUOTA-044, QUOTA-048, QUOTA-049, QUOTA-054, QUOTA-056, QUOTA-058
- `xfs-4k-quota-user`: QUOTA-002
- `xfs-4k-quota-noenforce`: QUOTA-003
- `xfs-4k-quota-group`: QUOTA-004
- `xfs-4k-quota-project`: QUOTA-005, SB-056
- `xfs-4k-quota-off`: QUOTA-010
- `xfs-4k-quota-unchecked`: QUOTA-009
- `xfs-4k-quota-btree`: QUOTA-017, QUOTA-050
- `xfs-4k-quota-bigtime`: QUOTA-033
- `xfs-4k-edit-quota`: QUOTA-023, QUOTA-029, QUOTA-032, QUOTA-036
- `xfs-4k-edit-quota-hole`: QUOTA-051
- `xfs-4k-edit-quota-v4bits-project`: QUOTA-079
- `xfs-4k-edit-quota-v4bits-group`: QUOTA-080
- `xfs-4k-rt`: INODE-034, RT-002, RT-005, RT-012, RT-015, RT-016
- `xfs-4k-rt-ext28k`: RT-003, RT-006, RT-007, RT-017
- `xfs-4k-rt-full`: RT-004, RT-050
- `xfs-4k-rt-bitmap`: RT-008, RT-009, RT-010, RT-011, RT-048
- `xfs-4k-rtgroups`: BMAP-026, INODE-020, INODE-032, METADIR-005, METADIR-010, METADIR-016, METADIR-017, METADIR-018, METADIR-019, METADIR-021, METADIR-034, REFLINK-035, RT-013, RT-014, RT-019, RT-021, RT-022, RT-027, RT-029, RT-030, RT-031, RT-033, RT-035, RT-036, RT-038, RT-040, RT-049, RT-051, RT-053, RT-054, SB-059
- `xfs-4k-rtgroups-many`: METADIR-033
- `xfs-4k-rtgroups-min`: RT-024
- `xfs-4k-rtgroups-max`: RT-020, RT-025
- `xfs-4k-rtgroups-count`: RT-026
- `xfs-4k-rtgroups-meta-uuid`: LOG-270, RT-032
- `xfs-4k-rt-edit`: INODE-077, RT-045
- `xfs-4k-zoned`: INODE-074, SB-031, ZONED-001, ZONED-003, ZONED-004, ZONED-008, ZONED-009
- `xfs-4k-zoned-gaps-bit`: SB-032
- `xfs-4k-zoned-gaps`: ZONED-005
- `xfs-4k-zoned-internal`: ZONED-002, ZONED-007, ZONED-020, ZONED-021
- `xfs-4k-zoned-reset`: ZONED-019
- `xfs-4k-extlog`: LOG-002, LOG-106
- `xfs-4k-log-su`: LOG-004, LOG-111
- `xfs-4k-log-su256k`: LOG-005
- `xfs-4k-log-ag0`: LOG-007
- `xfs-4k-log-min`: LOG-109, SB-047
- `xfs-4k-log-max`: LOG-108
- `xfs-4k-log-sizes`: LOG-031
- `xfs-4k-log-end`: LOG-014
- `xfs-4k-log-end-dirty`: LOG-123
- `xfs-4k-log-old-mkfs`: LOG-259
- `xfs-4k-log-zeroed`: LOG-012
- `xfs-4k-log-edit-crc`: LOG-258
- `xfs-4k-log-edit`: LOG-033
- `xfs-4k-log-irix`: LOG-034
- `xfs-4k-log-cycle-max`: LOG-218
- `xfs-4k-dirty`: ALLOC-022, ALLOC-023, LOG-015, LOG-016, LOG-028, LOG-041, LOG-043, LOG-051, LOG-052, LOG-056, LOG-062, LOG-066, LOG-067, LOG-069, LOG-070, LOG-077, LOG-080, LOG-103, LOG-146, LOG-155, LOG-156, LOG-157, LOG-158, LOG-168, LOG-176
- `xfs-4k-dirty-regions`: LOG-054
- `xfs-4k-dirty-many`: DIR-098, DIR-109, LOG-045, LOG-055, LOG-059, LOG-063, LOG-081, LOG-100, LOG-144, LOG-147, LOG-151, LOG-160, LOG-161, LOG-162, LOG-163, LOG-164, LOG-165, LOG-166, LOG-174, LOG-183, LOG-187, LOG-212, LOG-213, LOG-214, LOG-215
- `xfs-4k-dirty-wrapped`: LOG-017, LOG-021, LOG-101, LOG-122, LOG-125
- `xfs-4k-dirty-one-cycle`: LOG-018
- `xfs-4k-dirty-256k`: LOG-029, LOG-030, LOG-104
- `xfs-4k-dirty-reserved`: LOG-042
- `xfs-4k-dirty-dirblk`: LOG-057
- `xfs-4k-dirty-split`: LOG-046, LOG-137
- `xfs-4k-dirty-quotaoff`: LOG-083
- `xfs-4k-dirty-extlog`: LOG-023
- `xfs-4k-dirty-v4`: LOG-175
- `xfs-4k-dirty-quota`: LOG-061, LOG-082, LOG-149, LOG-152, LOG-153, LOG-154, LOG-232, LOG-257, QUOTA-053
- `xfs-4k-dirty-meta-uuid`: LOG-119, LOG-233, LOG-234
- `xfs-4k-dirty-growfs`: LOG-263
- `xfs-4k-dirty-orphans`: INODE-078, LOG-060, LOG-189, PPTR-015
- `xfs-4k-dirty-cow`: REFLINK-008, REFLINK-038, RMAP-012
- `xfs-4k-dirty-rt`: LOG-064, RT-052
- `xfs-4k-dirty-rtgroups`: LOG-169, LOG-170, LOG-216, LOG-229, LOG-256, LOG-266, REFLINK-042
- `xfs-4k-dirty-intents`: LOG-098, LOG-099
- `xfs-4k-dirty-old-kernel`: LOG-142, LOG-255
- `xfs-4k-dirty-32bit`: LOG-088, LOG-181
- `xfs-4k-log-append`: LOG-047, LOG-048, LOG-049, LOG-050, LOG-134, LOG-138, LOG-139
- `xfs-4k-log-append-empty`: LOG-022
- `xfs-4k-log-append-minimal`: LOG-145
- `xfs-4k-v4-log-append`: LOG-078
- `xfs-4k-log-append-done`: LOG-191, LOG-194, LOG-197, LOG-200, LOG-220, LOG-221, LOG-225
- `xfs-4k-log-append-efi`: LOG-085, LOG-086, LOG-190, LOG-192
- `xfs-4k-log-append-maps`: LOG-090, LOG-091, LOG-092, LOG-096, LOG-097, LOG-193, LOG-195, LOG-196, LOG-198, LOG-199, LOG-201, LOG-203
- `xfs-4k-log-append-efi-none`: LOG-219
- `xfs-4k-log-append-xattrs`: LOG-011, LOG-093, LOG-094, LOG-095, LOG-224, PPTR-019
- `xfs-4k-dirblk-split`: DIR-097, INOBT-010
- `xfs-4k-dirty-swapext`: LOG-071
- `xfs-4k-log-append-rmt`: LOG-167
- `xfs-4k-log-append-unmount`: LOG-141
- `xfs-4k-log-append-untyped`: LOG-171
- `xfs-4k-log-append-items`: LOG-065, LOG-079, LOG-172, LOG-180, LOG-182, LOG-184
- `xfs-4k-log-append-uuid`: LOG-264
- `xfs-4k-log-torn`: LOG-020, LOG-140
- `xfs-4k-log-torn-only`: LOG-127
- `xfs-4k-log-torn-tail`: LOG-261
- `xfs-4k-log-hole`: LOG-260
- `xfs-4k-log-crc-pad`: LOG-037
- `xfs-4k-edit-sb`: AG-010, LOG-010, SB-033
- `xfs-4k-edit-sb-shared`: SB-073
- `xfs-4k-edit-sb-inprogress`: SB-080
- `xfs-4k-edit-ro-compat`: SB-078
- `xfs-4k-edit-attr`: ACL-015, ATTR-002, ATTR-014, ATTR-015, ATTR-023, ATTR-040, ATTR-067, ATTR-070
- `xfs-4k-edit-dir`: DIR-095
- `xfs-4k-edit-inode`: BMAP-009, INODE-030, INODE-054, INODE-069, RMAP-018
- `xfs-4k-edit-orphans`: INODE-055
- `xfs-4k-edit-attr-fixed`: ACL-007, ACL-012, ATTR-025
- `xfs-4k-edit-inode-fixed`: SPECIAL-019
- `xfs-4k-edit-quota-fixed`: QUOTA-028
- `xfs-4k-v4-edit-sb-fixed`: SB-005
- `xfs-4k-attr-255`: ATTR-095
- `xfs-4k-attr-scattered`: ATTR-039, RMAP-002
- `xfs-4k-ci-twins`: DIR-123
- `xfs-4k-dir-empty-block`: DIR-076
- `xfs-4k-dir-large`: DIR-036, DIR-099, DIR-101
- `xfs-4k-dirty-big-counts`: LOG-178
- `xfs-4k-dirty-small-fields`: LOG-068, LOG-075, LOG-076
- `xfs-4k-dirty-small-record`: LOG-044, LOG-269
- `xfs-4k-dirty-v4-log1`: LOG-228, LOG-267
- `xfs-4k-edit-late`: ATTR-096, BMAP-082, SPECIAL-022
- `xfs-4k-leftovers`: ATTR-097, BMAP-083, BMAP-084, DIR-124, SYMLINK-021
- `xfs-4k-log-append-reuse`: LOG-271, LOG-272
- `xfs-4k-log-append-rt`: LOG-089, LOG-202, LOG-230, LOG-231
- `xfs-4k-lost-found-file`: DIR-122
- `xfs-4k-many-links`: INODE-014, INODE-040, LOG-006, SB-049
- `xfs-4k-quota-defaults`: QUOTA-081, REFLINK-043
- `xfs-4k-quota-removed`: QUOTA-052
- `xfs-4k-rt-split-extent`: RT-057
- `xfs-4k-rtgroups-odd`: ATTR-098, RT-023, RT-058
- `xfs-4k-short-volume`: AG-059
- `xfs-4k-sunit-moved`: SB-104
- `xfs-4k-v4-log2-admin`: LOG-268
- `xfs-4k-v4-no-attr-bit`: SB-105

## Invariant breaks

The 366 live invariants have 568 breaks; 568 have their break file. They come in two tiers, after the valid forms:

1. **One image per invariant, 366**: the break whose effect a reader can best get wrong: one that Linux refuses or fails on, else one it
   reports, else a silent one. A further break of the same invariant is in this tier too when Linux reacts to it in another way.
2. **The others, at most 202**: only their designs, built when they are asked for. The catalog run's harness has applied every one of them.

Which break is in tier 1 is decided by what the catalog run saw of each, not by the record's guess.

- `catalog/xfs/breaks/<invariant>-<n>.json` is break n of the record, an experiment of `run-break.py` with its own base; `make-designs.py break FILE`
  turns it into the design `xfs-<block size>-inv-<area>-<number>-<n>`, `check-break` says whether it can. No steps are written by hand.
- **No image holds two breaks.** `xfs_repair` gives one verdict for a volume, and a mount one refusal or shutdown: with two breaks, one that
  nobody notices would pass for noticed.
- **Small bases**: the volume and its log as small as the break allows (`size=64m`, `-l size=9m`). Such an image is about 14 MB as VHDX in the
  store, most of it empty blocks, and some kilobytes as published.

| Area | Invariants | Breaks | Break files |
|---|---|---|---|
| attr | 44 | 87 | 87 |
| dir | 64 | 93 | 93 |
| file | 38 | 67 | 67 |
| inode | 57 | 83 | 83 |
| log | 76 | 111 | 111 |
| metadir | 9 | 14 | 14 |
| quota | 4 | 5 | 5 |
| rt | 20 | 23 | 23 |
| shared | 4 | 5 | 5 |
| volume | 50 | 80 | 80 |

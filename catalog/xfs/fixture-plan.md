# XFS fixture plan: every case and the fixture that will hold it

Written by `.claude/skills/corpus-xfs/scripts/make-plan.py` from `cases.jsonl` and `case-rules.tsv`; run it again after either changes,
and change a placement in its `ROUTES`. Each active case has one home in [fixture-plan.tsv](fixture-plan.tsv) (`id`, `home`, `forms`: the
other forms of its rule and the fixture that holds each, `needs`: the other settings of its variants and the fixture that has each, `method`, `note`). The designs say
how each image is made.

## Totals

- **126 fixtures**: the base and 125 others; 87 hold a single case.
- **241 cases placed**, **0 left out**, 241 in all. The base holds 51.
- A volume-wide value (the version, a feature, a size, a log state) is one per image, so it makes a fixture of its own; field edits
  share an image within one area where the fields do not overlap.

The base command is the format of `designs/xfs-4k-default.json`: every feature mkfs.xfs 7.3.0 turns on by default, named. Each fixture below
adds its options to it or replaces the values it names (`crc=0` takes every v5 feature away). Sizes are the disk's, in MiB, data and
other device; the images are sparse.

## Fixtures

| Slug | Format (against the base) | Volume state | Disk (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `xfs-4k-default` | (the defaults, every feature named) | clean | 300 | 51 | What the mkfs.xfs 7.3.0 defaults and the driver make: files, extents, B-trees, attributes, ACLs, directories, links, special files, times, flags, shared extents |
| `xfs-4k-plain-forms` | -n parent=0 | clean | 300 | 2 | Plain forms without parent pointers: the largest attribute fork inside an inode, attribute and folder forks in many extents, gaps in a small folder, one file in several folders, a whiteout |
| `xfs-4k-attr-dir` | (defaults) | clean | 300 | 10 | Attribute leaves and trees and large directories at their edges: full leaves, holes, equal hashes, remote values in pieces, B-tree forks of both kinds, node form of two levels, full and missing free blocks |
| `xfs-4k-bmap` | (defaults) | clean | 300 | 3 | Fragmented files: B-trees of three levels, full leaves and roots, both forks as B-trees |
| `xfs-4k-trees` | --unsupported -d agcount=4 -l size=4096b | clean | 300 | 1 | Free space, inode, reverse map and refcount trees of two and more levels, uneven heights, full leaves |
| `xfs-4k-short-ag` | -d size=1000m,agsize=262144000 | clean | 1000 | 1 | A last AG shorter than the others, with free space, inodes and extents at its end |
| `xfs-4k-short-ag-grown` | grown with xfs_growfs by 64 to 4095 blocks | clean | 304 | 1 | A last AG smaller than mkfs makes |
| `xfs-4k-single-ag` | --unsupported -d agcount=1 | clean | 300 | 1 | One AG, no secondary superblock |
| `xfs-1k-huge` | -b size=1024 -d size=5t,agcount=10 (sparse) | clean | 5242880 | 3 | Inode and block numbers above 32 bits whose low halves are those of other files; an entry with the number 0xffffffff |
| `xfs-4k-long-extent` | -d size=20g,agcount=2 (sparse) | clean | 20480 | 1 | An extent of the largest length, preallocated |
| `xfs-4k-odd-ag` | -d agsize=19201b | clean | 301 | 1 | An AG size that is no power of two |
| `xfs-4k-stripe` | -d su=64k,sw=4 | clean | 600 | 2 | Stripe unit and width, the root inode's place behind them |
| `xfs-4k-sector4k` | -s size=4096 | clean | 300 | 1 | 4096-byte sectors: AG headers, AGFL slots, log records padded to the sector |
| `xfs-64k-sector32k` | -b size=65536 -s size=32768 | clean | 1024 | 1 | The largest sector size; needs a kernel with large block support (no 64 KiB pages) |
| `xfs-64k-blocks` | -b size=65536; mount with usrquota | clean | 1024 | 1 | 64 KiB blocks: directory, attribute and remote value blocks |
| `xfs-1k-blocks` | -b size=1024 -s size=1024; mount with usrquota; -L of 12 bytes | clean | 300 | 3 | 1 KiB blocks with fragmented free space: free space trees of three levels, a bmbt of four, symlinks and remote values of several blocks and extents, seven dquots a block |
| `xfs-4k-dir-node-level2` | -n parent=0 | clean | 300 | 1 | A folder of 210000 names, whose hash index has two levels of nodes |
| `xfs-4k-log-admin-uuid` | then xfs_admin -U | clean | 300 | 1 | A log that a tool formatted at cycle 2 |
| `xfs-4k-dirblk` | -n size=8192 | clean | 300 | 2 | Directory blocks of two filesystem blocks in block, leaf and node form, one split over extents |
| `xfs-4k-inode256-v4` | -m crc=0 -i size=256 | clean | 300 | 1 | 256-byte inodes (v4 only) |
| `xfs-4k-inode1k` | -i size=1024; one field edit | clean (edited) | 300 | 1 | 1024-byte inodes; an attribute of the largest name and value the short form takes |
| `xfs-4k-inode2k` | -i size=2048 | clean | 300 | 1 | 2048-byte inodes: a large short attribute fork and short directory |
| `xfs-4k-no-metadir` | -m metadir=0,uquota,gquota,pquota | clean | 300 | 1 | The quota inodes in the superblock, no metadata directory |
| `xfs-4k-no-bigtime` | -m bigtime=0 | clean | 300 | 1 | Old timestamps on v3 inodes |
| `xfs-4k-no-parent` | -n parent=0 | clean | 300 | 4 | No parent pointers: symlinks and short forks with their whole room |
| `xfs-4k-upgraded` | made with bigtime=0,nrext64=0, then xfs_admin -O | clean | 300 | 2 | Inodes of both forms beside each other after a feature was turned on |
| `xfs-4k-v5-no-ftype` | -m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 7.3 | clean | 300 | 1 | v5 without file types in directories |
| `xfs-4k-edit-orphans-lost` | -n parent=0; field edit | clean (edited) | 300 | 1 | Orphans without a name on the unlinked lists; xfs_repair moves them to lost+found |
| `xfs-4k-dirty-growfs-rt` | -m metadir=1 -r rtdev=; xfs_growfs -R, then the cut | dirty log | 300+96 | 1 | A grown realtime section that only the log knows |
| `xfs-4k-ftype-moved` | field edits of every superblock | clean (edited) | 300 | 1 | v5 whose file type bit is the v4 one |
| `xfs-4k-meta-uuid` | xfs_admin -U after the format | clean | 300 | 1 | A changed UUID: metadata keeps the old one in sb_meta_uuid |
| `xfs-4k-label12` | -L of 12 bytes, some above 0x7f; -i maxpct=0 | clean | 300 | 2 | A label that fills its field and is not ASCII, no limit on inode space |
| `xfs-4k-needsrepair` | sb NEEDSREPAIR set by xfs_admin -O cut off | clean | 300 | 1 | NEEDSREPAIR: the driver refuses, xfs_repair clears it |
| `xfs-4k-ci` | -n version=ci | clean | 300 | 2 | ASCII case-insensitive names on v5: block, leaf and node form, bytes above 0x7f, parent pointers |
| `xfs-4k-v4` | -m crc=0 -l size=854b -n ftype=0 -i size=512 | clean | 300 | 9 | Version 4: every structure without checksums, v2 inodes, directory entries without a type |
| `xfs-4k-v4-bits` | -m crc=0 -n ftype=1 -i align=1,projid32bit=0,attr=2 -l lazy-count=0 -d su=64k,sw=2 -s size=4096 | clean | 600 | 1 | Version 4 feature bits that are off in xfs-4k-v4 |
| `xfs-512-v4` | -m crc=0 -b size=512; mount with usrquota | clean | 300 | 3 | 512-byte blocks: the smallest tree and attribute blocks, symlinks of two blocks |
| `xfs-4k-v4-ci` | -m crc=0 -n version=ci | clean | 300 | 1 | Case-insensitive names on v4 (the BORG bit) |
| `xfs-4k-v4-rt` | -m crc=0 -r rtdev=,extsize=4096; field edit of a link's size | clean (edited) | 300+64 | 2 | Version 4 with a realtime device: an extent tree of a realtime file, and links with bytes that a careless reader takes for more |
| `xfs-4k-v4-attr1` | -m crc=0 -s size=1024 -i attr=1 | clean | 300 | 1 | The fixed attribute fork offset |
| `xfs-4k-v4-log1` | -m crc=0 -l version=1 | clean | 300 | 1 | Version 1 log records; no attribute, so the version bit stays clear |
| `xfs-4k-v4-edit-sb-misplaced` | -m crc=0 -n ftype=0 -i projid32bit=0 -l lazy-count=0; field edit | clean (edited) | 300 | 1 | The features2 bits in sb_bad_features2 alone |
| `xfs-4k-v4-edit-sb-morebits` | -m crc=0 -n ftype=0; field edit | clean (edited) | 300 | 1 | sb_features2 that MOREBITS does not announce |
| `xfs-4k-v4-edit-inode` | -m crc=0; field edits | clean (edited) | 300 | 1 | v4 inodes with v1 cores, DMAPI fields, flush counters |
| `xfs-4k-xfsprogs-1-3-0` | mkfs.xfs of xfsprogs 1.3.0 -d unwritten=0, written by Linux 2.6.12 | clean | 300 | 1 | The past format without unwritten extents, attr2 and lazy counters |
| `xfs-4k-kernel-2-6-12` | -m crc=0 with xfsprogs 1.3.0, written by Linux 2.6.12 | clean | 300 | 1 | Version 1 inodes written by a driver of their time |
| `xfs-4k-quota` | -m metadir=1; mounts with uquota,gquota,pquota | clean | 300 | 2 | Dquots of the three types in the metadata directory: limits, timers, holes, large ids |
| `xfs-4k-rt` | -m metadir=0 -r rtdev=,extsize=4096 | clean | 300+64 | 1 | The realtime device without groups: bitmap and summary files without headers |
| `xfs-4k-rt-ext28k` | -m metadir=0 -r rtdev=,extsize=28k, a size that is no multiple | clean | 300+64 | 1 | Realtime extents of seven blocks, a tail that no extent uses |
| `xfs-4k-rt-full` | -m metadir=0,rmapbt=0,reflink=0 -r rtdev=,extsize=1g | clean | 300+4096 | 1 | A realtime device of four extents of 1 GiB, the largest size, without a free one |
| `xfs-4k-rt-bitmap` | -m metadir=0 -r rtdev=, 160000 extents | clean | 300+640 | 1 | A bitmap of several blocks, free runs over word and block boundaries, one bitmap full |
| `xfs-4k-rtgroups` | -m metadir=1,rmapbt=1,reflink=1 -r rtdev=,rgsize=16m | clean | 300+72 | 2 | Realtime groups: superblock, bitmap and summary with headers, reverse map and refcount trees, a short last group |
| `xfs-4k-rtgroups-min` | -m metadir=1 -r rtdev=,size=64k,rgsize=8k | clean | 300+1 | 1 | Realtime groups of two extents |
| `xfs-4k-rtgroups-max` | -m metadir=1 -r rtdev=,rgsize=8796093018112 | clean | 1500+64 | 1 | A realtime group size of 2^31-1 blocks: a bitmap of 259 MiB on the data device, which must leave every AG room |
| `xfs-4k-rtgroups-meta-uuid` | -m metadir=1 -r rtdev=; xfs_admin -U | clean | 300+64 | 1 | The realtime superblock after a UUID change |
| `xfs-4k-zoned` | -r zoned=1,rtdev= on an ordinary disk | clean | 300+1280 | 1 | A zoned realtime device: groups as zones, no bitmap, used block counters, zone gaps off |
| `xfs-4k-zoned-gaps` | -r rtdev= on a null_blk with zone capacity below its size, in the VM, then copied to an ordinary disk | clean | 300+256 | 1 | Zones with a gap |
| `xfs-4k-zoned-internal` | -r zoned=1 on one device | clean | 1600 | 2 | The realtime section behind the data section of one device; five groups |
| `xfs-4k-extlog` | -l logdev=,size=64m -r rtdev= | clean | 300+64+64 | 1 | A log on its own device, beside a realtime device |
| `xfs-4k-log-su256k` | -l su=256k | clean | 300 | 1 | The largest log stripe unit |
| `xfs-4k-log-max` | --unsupported -l size=2038m -d agcount=1 (sparse) | clean | 4096 | 1 | The largest log (almost all zero) |
| `xfs-4k-log-end` | a log written round once; the last mount's unmount record ends the ring | clean | 300 | 1 | Head at the wrap point of a clean log full of older cycles |
| `xfs-4k-log-old-mkfs` | mkfs.xfs 3.2.4 -l su=64k | clean | 300 | 1 | An unmount record longer than its h_size |
| `xfs-4k-log-zeroed` | $EDIT log-zero | clean (edited) | 300 | 1 | A log of zeros |
| `xfs-4k-log-edit` | field edits of the clean log's unmount record | clean (edited) | 300 | 1 | A wrong checksum, other formats, reserved bytes |
| `xfs-4k-log-irix` | field edits of the clean log's unmount record | clean (edited) | 300 | 1 | A header without a UUID and format |
| `xfs-4k-log-cycle-max` | field edits: every cycle number near 0xffffffff | clean (edited) | 300 | 1 | The cycle number at its largest |
| `xfs-4k-dirty` | fsync, then the VM is cut off | dirty log | 300 | 4 | A small dirty log: buffers of the common types, inodes, inode creation |
| `xfs-4k-dirty-regions` | -n size=65536,parent=0 | dirty log | 300 | 1 | One checkpoint over several records with a folder block of 64 KiB in 257 regions |
| `xfs-4k-dirty-many` | many transactions, then the cut | dirty log | 300 | 5 | Checkpoints over several records, relogged and cancelled buffers, large directories and attributes in the log |
| `xfs-4k-dirty-wrapped` | --unsupported -l size=2001b; many transactions, then the cut | dirty log | 300 | 2 | A dirty log over the end of the ring, a record over the end |
| `xfs-4k-dirty-one-cycle` | --unsupported -l size=2001b; the cut where the last record ends the ring | dirty log | 300 | 1 | A dirty log whose first and last block carry one cycle |
| `xfs-4k-dirty-256k` | mount with logbsize=256k, large checkpoints | dirty log | 300 | 2 | Records with extended headers, at the largest size |
| `xfs-4k-dirty-split` | -n size=65536; mount with logbsize=16k; the cut after directory changes | dirty log | 300 | 1 | A 64 KiB directory block as one region over more than two records |
| `xfs-4k-dirty-quotaoff` | -m crc=0 -n ftype=0, written by Linux 3.10; mount with uquota; xfs_quota off, then the cut | dirty log | 300 | 1 | Quotaoff items: no driver of today writes them |
| `xfs-4k-dirty-extlog` | -l logdev=; the cut | dirty log | 300+64 | 1 | A dirty log on its own device |
| `xfs-4k-dirty-quota` | mount with uquota,gquota,pquota; the cut | dirty log | 300 | 1 | Dquot items and quota file buffers |
| `xfs-4k-dirty-meta-uuid` | xfs_admin -U, then the cut | dirty log | 300 | 1 | Record headers with the new UUID, metadata with the old one; one checkpoint in one record |
| `xfs-4k-dirty-growfs` | xfs_growfs, then the cut | dirty log | 400 | 1 | A grown volume whose new AG count is in the log alone |
| `xfs-4k-dirty-orphans` | open unlinked files; the cut | dirty log | 300 | 1 | Inodes on the unlinked lists |
| `xfs-4k-dirty-rt` | -m metadir=0 -r rtdev=; the cut | dirty log | 300+64 | 1 | Bitmap and summary buffers without headers |
| `xfs-4k-dirty-rtgroups` | -m metadir=1,rmapbt=1,reflink=1 -r rtdev=; the cut | dirty log | 300+64 | 1 | Realtime items and buffers with headers |
| `xfs-4k-dirty-intents` | a debugger break between an intent and its done item | dirty log | 300 | 1 | Unfinished intents the driver left: extent free, reverse map, refcount, block map, attribute, exchange |
| `xfs-4k-dirty-old-kernel` | -m crc=1, Linux 3.10; the cut | dirty log | 300 | 1 | Items older drivers wrote: inode chunks as buffers, old transaction types |
| `xfs-4k-dirty-32bit` | records in the 32-bit layout, $EDIT log-append | dirty log (edited) | 300 | 2 | Items with the sizes of a 32-bit kernel |
| `xfs-4k-log-append` | $EDIT log-append | dirty log (edited) | 300 | 3 | One transaction with unusual ops: reserved bytes, ops of other transactions, odd flags |
| `xfs-4k-v4-log-append` | -m crc=0; $EDIT log-append | dirty log (edited) | 300 | 1 | v2 inode items against the flush counter of the inode on the disk |
| `xfs-4k-log-append-done` | $EDIT log-append | dirty log (edited) | 300 | 2 | Intents with their done item, a done item alone: recovery has nothing to finish |
| `xfs-4k-log-append-efi` | $EDIT log-append | dirty log (edited) | 300 | 1 | Extent free intents that recovery finishes, of one extent and many |
| `xfs-4k-log-append-maps` | $EDIT log-append | dirty log (edited) | 300 | 2 | Reverse map, refcount, block map and exchange intents that recovery finishes |
| `xfs-4k-log-append-xattrs` | sb LOG_XATTRS set, $EDIT log-append | dirty log (edited) | 300 | 2 | Logged attribute operations |
| `xfs-4k-dirblk-split` | --unsupported -m finobt=0,rmapbt=0,reflink=0 -n size=8192 | clean | 128 | 1 | A folder block in two extents that do not touch |
| `xfs-4k-dirty-swapext` | --unsupported -m rmapbt=0 | dirty log | 128 | 1 | Two files that exchanged their extent trees just before the crash |
| `xfs-4k-log-append-items` | $EDIT log-append | dirty log (edited) | 300 | 3 | Buffer and inode items against a newer block on the disk, unknown types, reserved fields |
| `xfs-4k-log-append-uuid` | $EDIT log-append | dirty log (edited) | 300 | 1 | A buffer item against a newer block that carries another UUID |
| `xfs-4k-log-torn` | a dirty log with the last record damaged | dirty log (edited) | 300 | 1 | A torn write at the head |
| `xfs-4k-log-torn-only` | a clean log with one damaged record behind it | clean log (edited) | 300 | 1 | A torn write that leaves nothing to replay |
| `xfs-4k-log-torn-tail` | a dirty log with the tail record damaged | dirty log (edited) | 300 | 1 | An overwritten tail |
| `xfs-4k-log-hole` | a dirty wrapped log with a hole | dirty log (edited) | 300 | 1 | A record that was never written between others |
| `xfs-4k-log-crc-pad` | a dirty log with checksums over the other header size | dirty log (edited) | 300 | 1 | The checksum an older 32-bit writer computed |
| `xfs-4k-edit-sb` | field edits, several fields that do not overlap | clean (edited) | 300 | 1 | Reserved and unused superblock and AG header fields, the LOG_XATTRS bit on a clean log |
| `xfs-4k-edit-sb-inprogress` | field edit | clean (edited) | 300 | 1 | sb_inprogress left set |
| `xfs-4k-edit-ro-compat` | field edit | clean (edited) | 300 | 1 | An unknown ro_compat bit: read-only mounts alone |
| `xfs-4k-edit-attr` | field edits | clean (edited) | 300 | 3 | Attribute forms no writer of today leaves |
| `xfs-4k-edit-inode` | field edits | clean (edited) | 300 | 3 | Inode fields at their limits |
| `xfs-4k-edit-attr-fixed` | field edits | clean (edited) | 300 | 2 | The forms of `xfs-4k-edit-attr` that xfs_repair changes |
| `xfs-4k-edit-inode-fixed` | field edits | clean (edited) | 300 | 1 | The forms of `xfs-4k-edit-inode` that xfs_repair changes |
| `xfs-4k-attr-255` | see its design | see its design | 300 | 1 | 255 attributes in the inode, the most that the one-byte count holds. |
| `xfs-4k-attr-scattered` | see its design | see its design | 128 | 1 | An attribute value of three blocks that lie apart, on a volume whose free blocks are all single. |
| `xfs-4k-ci-twins` | see its design | see its design | 300 | 1 | A volume without case in its names (ASCII), with a folder that holds both a and A. |
| `xfs-4k-dir-empty-block` | see its design | see its design | 300 | 1 | A folder with a data block in its middle that holds no entry: one unused region, as a removal leaves it that has no space to free the block. |
| `xfs-4k-dirty-small-fields` | see its design | see its design | 300 | 2 | A dirty log with inodes in the older fields: times in seconds and nanoseconds, small extent counters; and the extent list and the tree root of a file as the log holds them. |
| `xfs-4k-dirty-small-record` | see its design | see its design | 300 | 1 | A small dirty log written with 64 KiB log buffers: every record has two header blocks, though its data would do with one. |
| `xfs-4k-dirty-v4-log1` | see its design | see its design | 300 | 2 | A version 4 volume with a dirty version 1 log: records of one header block that are not filled up to 512 bytes, and a new chunk of inodes logged as buffers. |
| `xfs-4k-edit-late` | see its design | see its design | 300 | 1 | Three forms made by a field edit on a volume without reverse map and parent pointers: a device number with bits that Linux drops, two attributes of one name of which one is unfinished, and an extent whose end passes block 2^54. |
| `xfs-4k-leftovers` | see its design | see its design | 300 | 3 | What the driver leaves behind the live part of an inode: a removed attribute, an old extent record, the end of an older link target. Also a file with data at 16 TiB, and two names that differ only by case. |
| `xfs-4k-log-append-reuse` | see its design | see its design | 300 | 2 | A dirty log with a logged block that was freed and is a file's data now, and with a pending intent that maps an unwritten extent. |
| `xfs-4k-log-append-rt` | see its design | see its design | 300 | 2 | A dirty log with items for realtime files on a volume with realtime groups: intents that are done and a change of mode behind them, a change of an extent map and an exchange of two files that are open. |
| `xfs-4k-many-links` | see its design | see its design | 300 | 1 | A file with 65536 names, one more than 16 bits hold, and an access list of the most entries that a value of 65536 bytes takes; the log is the smallest that mkfs.xfs takes for the volume. |
| `xfs-4k-rt-split-extent` | see its design | see its design | 300 | 1 | A realtime file cut down inside its last realtime extent of 64 KiB: one written record and one unwritten record behind the end share the extent. |
| `xfs-4k-rtgroups-odd` | see its design | see its design | 300 | 2 | Three realtime groups of 12288 blocks, which is no power of two, with file data in a group above 0; and a realtime file whose attributes lie in blocks of the data device. |
| `xfs-4k-short-volume` | see its design | see its design | 133 | 1 | A file system shorter than its image: mkfs.xfs left out a last group below 16 MiB, so 5 MiB behind the file system belong to no group. |
| `xfs-4k-v4-log2-admin` | see its design | see its design | 300 | 1 | A version 4 volume moved to log version 2 by xfs_admin and not mounted since: the log still holds version 1 records. |
| `xfs-4k-v4-no-attr-bit` | see its design | see its design | 300 | 1 | A version 4 volume whose attribute bit is clear although a file has an attribute. |
| `xfs-1k-bmap` | see its design | see its design | 300 | 0 | A fragmented file on 1 KiB blocks: an extent tree of three levels. |
| `xfs-4k-edit-orphan-fifo` | see its design | see its design | 300 | 0 | A FIFO with a link count of 0 that still has its name, on an unlinked list of an allocation group, on a volume with a clean log. |

## Left out

- By writer: no case needs Windows, macOS, DOS or NetBSD as its writer; IRIX forms are made by field edits.

## Cases by fixture

- `xfs-4k-default`: ACL-002, ACL-003, ACL-009, AG-005, AG-018, ALLOC-003, ATTR-004, ATTR-005, ATTR-011, ATTR-012, ATTR-017, ATTR-019, ATTR-024, ATTR-029, ATTR-031, ATTR-036, ATTR-037, BMAP-006, BMAP-007, BMAP-017, BMAP-028, BMAP-033, DIR-006, DIR-010, DIR-015, DIR-017, DIR-025, DIR-031, DIR-039, DIR-042, DIR-045, INOBT-002, INOBT-009, INODE-013, INODE-015, INODE-049, INODE-059, INODE-075, LOG-013, METADIR-001, PPTR-002, PPTR-018, REFLINK-013, RMAP-001, SB-002, SB-052, SB-060, SPECIAL-003, SPECIAL-004, SPECIAL-008, SYMLINK-008
- `xfs-4k-plain-forms`: ATTR-007, DIR-037
- `xfs-4k-attr-dir`: ATTR-027, ATTR-033, ATTR-034, ATTR-068, DIR-019, DIR-020, DIR-028, DIR-032, DIR-035, DIR-080
- `xfs-4k-bmap`: BMAP-035, BMAP-036, BMAP-038
- `xfs-4k-trees`: REFLINK-037
- `xfs-4k-short-ag`: INOBT-012
- `xfs-4k-short-ag-grown`: AG-003
- `xfs-4k-single-ag`: AG-033
- `xfs-1k-huge`: DIR-004, DIR-005, DIR-043
- `xfs-4k-long-extent`: BMAP-008
- `xfs-4k-odd-ag`: AG-036
- `xfs-4k-stripe`: INOBT-028, SB-053
- `xfs-4k-sector4k`: SB-041
- `xfs-64k-sector32k`: SB-042
- `xfs-64k-blocks`: SB-039
- `xfs-1k-blocks`: SB-037, SYMLINK-006, SYMLINK-018
- `xfs-4k-dir-node-level2`: DIR-033
- `xfs-4k-log-admin-uuid`: LOG-270
- `xfs-4k-dirblk`: DIR-021, DIR-100
- `xfs-4k-inode256-v4`: SB-043
- `xfs-4k-inode1k`: ATTR-006
- `xfs-4k-inode2k`: SB-046
- `xfs-4k-no-metadir`: SB-071
- `xfs-4k-no-bigtime`: INODE-028
- `xfs-4k-no-parent`: BMAP-011, DIR-007, SYMLINK-002, SYMLINK-020
- `xfs-4k-upgraded`: INODE-079, INODE-084
- `xfs-4k-v5-no-ftype`: SB-101
- `xfs-4k-edit-orphans-lost`: AG-015
- `xfs-4k-dirty-growfs-rt`: LOG-265
- `xfs-4k-ftype-moved`: SB-102
- `xfs-4k-meta-uuid`: SB-035
- `xfs-4k-label12`: SB-048, SB-076
- `xfs-4k-needsrepair`: SB-026
- `xfs-4k-ci`: DIR-040, DIR-104
- `xfs-4k-v4`: ACL-005, ATTR-016, ATTR-035, BMAP-014, DIR-002, DIR-014, DIR-024, DIR-030, SB-001
- `xfs-4k-v4-bits`: SB-015
- `xfs-512-v4`: ATTR-032, SB-036, SYMLINK-007
- `xfs-4k-v4-ci`: SB-010
- `xfs-4k-v4-rt`: BMAP-085, INODE-086
- `xfs-4k-v4-attr1`: SB-013
- `xfs-4k-v4-log1`: LOG-032
- `xfs-4k-v4-edit-sb-misplaced`: SB-081
- `xfs-4k-v4-edit-sb-morebits`: SB-066
- `xfs-4k-v4-edit-inode`: METADIR-029
- `xfs-4k-xfsprogs-1-3-0`: BMAP-080
- `xfs-4k-kernel-2-6-12`: INODE-003
- `xfs-4k-quota`: QUOTA-008, QUOTA-054
- `xfs-4k-rt`: RT-016
- `xfs-4k-rt-ext28k`: RT-003
- `xfs-4k-rt-full`: RT-004
- `xfs-4k-rt-bitmap`: RT-010
- `xfs-4k-rtgroups`: RT-033, RT-040
- `xfs-4k-rtgroups-min`: RT-024
- `xfs-4k-rtgroups-max`: RT-025
- `xfs-4k-rtgroups-meta-uuid`: RT-032
- `xfs-4k-zoned`: ZONED-001
- `xfs-4k-zoned-gaps`: ZONED-005
- `xfs-4k-zoned-internal`: ZONED-020, ZONED-021
- `xfs-4k-extlog`: LOG-002
- `xfs-4k-log-su256k`: LOG-005
- `xfs-4k-log-max`: LOG-108
- `xfs-4k-log-end`: LOG-014
- `xfs-4k-log-old-mkfs`: LOG-259
- `xfs-4k-log-zeroed`: LOG-012
- `xfs-4k-log-edit`: LOG-033
- `xfs-4k-log-irix`: LOG-034
- `xfs-4k-log-cycle-max`: LOG-218
- `xfs-4k-dirty`: LOG-015, LOG-069, LOG-070, LOG-080
- `xfs-4k-dirty-regions`: LOG-054
- `xfs-4k-dirty-many`: LOG-081, LOG-100, LOG-147, LOG-183, LOG-187
- `xfs-4k-dirty-wrapped`: LOG-017, LOG-122
- `xfs-4k-dirty-one-cycle`: LOG-018
- `xfs-4k-dirty-256k`: LOG-029, LOG-030
- `xfs-4k-dirty-split`: LOG-137
- `xfs-4k-dirty-quotaoff`: LOG-083
- `xfs-4k-dirty-extlog`: LOG-023
- `xfs-4k-dirty-quota`: LOG-082
- `xfs-4k-dirty-meta-uuid`: LOG-233
- `xfs-4k-dirty-growfs`: LOG-263
- `xfs-4k-dirty-orphans`: LOG-060
- `xfs-4k-dirty-rt`: RT-052
- `xfs-4k-dirty-rtgroups`: LOG-256
- `xfs-4k-dirty-intents`: LOG-099
- `xfs-4k-dirty-old-kernel`: LOG-142
- `xfs-4k-dirty-32bit`: LOG-088, LOG-181
- `xfs-4k-log-append`: LOG-047, LOG-048, LOG-138
- `xfs-4k-v4-log-append`: LOG-078
- `xfs-4k-log-append-done`: LOG-221, LOG-225
- `xfs-4k-log-append-efi`: LOG-085
- `xfs-4k-log-append-maps`: LOG-092, LOG-199
- `xfs-4k-log-append-xattrs`: LOG-011, LOG-094
- `xfs-4k-dirblk-split`: DIR-097
- `xfs-4k-dirty-swapext`: LOG-071
- `xfs-4k-log-append-items`: LOG-065, LOG-079, LOG-184
- `xfs-4k-log-append-uuid`: LOG-264
- `xfs-4k-log-torn`: LOG-020
- `xfs-4k-log-torn-only`: LOG-127
- `xfs-4k-log-torn-tail`: LOG-261
- `xfs-4k-log-hole`: LOG-260
- `xfs-4k-log-crc-pad`: LOG-037
- `xfs-4k-edit-sb`: LOG-010
- `xfs-4k-edit-sb-inprogress`: SB-080
- `xfs-4k-edit-ro-compat`: SB-078
- `xfs-4k-edit-attr`: ATTR-002, ATTR-015, ATTR-023
- `xfs-4k-edit-inode`: INODE-030, INODE-054, INODE-069
- `xfs-4k-edit-attr-fixed`: ACL-007, ATTR-025
- `xfs-4k-edit-inode-fixed`: SPECIAL-019
- `xfs-4k-attr-255`: ATTR-095
- `xfs-4k-attr-scattered`: ATTR-039
- `xfs-4k-ci-twins`: DIR-123
- `xfs-4k-dir-empty-block`: DIR-076
- `xfs-4k-dirty-small-fields`: LOG-068, LOG-075
- `xfs-4k-dirty-small-record`: LOG-269
- `xfs-4k-dirty-v4-log1`: LOG-228, LOG-267
- `xfs-4k-edit-late`: BMAP-082
- `xfs-4k-leftovers`: BMAP-084, DIR-124, SYMLINK-021
- `xfs-4k-log-append-reuse`: LOG-271, LOG-272
- `xfs-4k-log-append-rt`: LOG-202, LOG-230
- `xfs-4k-many-links`: INODE-014
- `xfs-4k-rt-split-extent`: RT-057
- `xfs-4k-rtgroups-odd`: ATTR-098, RT-058
- `xfs-4k-short-volume`: AG-059
- `xfs-4k-v4-log2-admin`: LOG-268
- `xfs-4k-v4-no-attr-bit`: SB-105

## Invariant breaks

The 367 live invariants have 569 breaks; 569 have their break file. They come in two tiers, after the valid forms:

1. **One image per invariant, 367**: the break whose effect a reader can best get wrong: one that Linux refuses or fails on, else one it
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
| rt | 21 | 24 | 24 |
| shared | 4 | 5 | 5 |
| volume | 50 | 80 | 80 |

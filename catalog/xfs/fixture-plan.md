# XFS fixture plan: every case and the fixture that will hold it

Written by `.claude/skills/corpus-xfs/scripts/make-plan.py` from `cases.jsonl` and `tally-rules.tsv`; run it again after either changes,
and change a placement in its `ROUTES`. Each valid case has one home in [fixture-plan.tsv](fixture-plan.tsv) (`id`, `home`, `forms`: the
other forms of its rule and the fixture that holds each, `needs`: the other settings of its variants and the fixture that has each, `method`, `note`). The designs say
how each image is made.

## Totals

- **117 fixtures**: the base and 116 others; 86 hold a single case.
- **212 cases placed**, **0 left out**, 212 in all. The base holds 41.
- A volume-wide value (the version, a feature, a size, a log state) is one per image, so it makes a fixture of its own; field edits
  share an image within one area where the fields do not overlap.

The base command is the format of `designs/xfs-val-4k-default.json`: every feature mkfs.xfs 7.3.0 turns on by default, named. Each fixture below
adds its options to it or replaces the values it names (`crc=0` takes every v5 feature away). Sizes are the disk's, in MiB, data and
other device; the images are sparse.

## Fixtures

| Slug | Format (against the base) | Volume state | Disk (MiB) | Cases | Purpose |
|---|---|---|---|---|---|
| `xfs-val-4k-default` | (the defaults, every feature named) | clean | 300 | 41 | What the mkfs.xfs 7.3.0 defaults and the driver make: files, extents, B-trees, attributes, ACLs, directories, links, special files, times, flags, shared extents |
| `xfs-val-4k-plain-forms` | -n parent=0 | clean | 300 | 2 | Plain forms without parent pointers: the largest attribute fork inside an inode, attribute and folder forks in many extents, gaps in a small folder, one file in several folders, a whiteout |
| `xfs-val-4k-attr-dir` | (defaults) | clean | 300 | 9 | Attribute leaves and trees and large directories at their edges: full leaves, holes, equal hashes, remote values in pieces, B-tree forks of both kinds, node form of two levels, full and missing free blocks |
| `xfs-val-4k-bmap` | (defaults) | clean | 300 | 3 | Fragmented files: B-trees of three levels, full leaves and roots, both forks as B-trees |
| `xfs-val-ag-009` | --unsupported -d agcount=4 -l size=4096b | clean | 300 | 1 | Free space, inode, reverse map and refcount trees of two and more levels, uneven heights, full leaves |
| `xfs-val-inobt-003` | -d size=1000m,agsize=262144000 | clean | 1000 | 2 | A last AG shorter than the others, with free space, inodes and extents at its end |
| `xfs-val-ag-001` | grown with xfs_growfs by 64 to 4095 blocks | clean | 304 | 1 | A last AG smaller than mkfs makes |
| `xfs-val-ag-005` | --unsupported -d agcount=1 | clean | 300 | 1 | One AG, no secondary superblock |
| `xfs-val-1k-huge` | -b size=1024 -d size=5t,agcount=10 (sparse) | clean | 5242880 | 3 | Inode and block numbers above 32 bits whose low halves are those of other files; an entry with the number 0xffffffff |
| `xfs-val-extent-003` | -d size=20g,agcount=2 (sparse) | clean | 20480 | 1 | An extent of the largest length, preallocated |
| `xfs-val-4k-stripe` | -d su=64k,sw=4 | clean | 600 | 1 | Stripe unit and width, the root inode's place behind them |
| `xfs-val-super-012` | -b size=65536 -s size=32768 | clean | 1024 | 1 | The largest sector size; needs a kernel with large block support (no 64 KiB pages) |
| `xfs-val-super-011` | -b size=65536; mount with usrquota | clean | 1024 | 1 | 64 KiB blocks: directory, attribute and remote value blocks |
| `xfs-val-1k-blocks` | -b size=1024 -s size=1024; mount with usrquota; -L of 12 bytes | clean | 300 | 3 | 1 KiB blocks with fragmented free space: free space trees of three levels, a bmbt of four, symlinks and remote values of several blocks and extents, seven dquots a block |
| `xfs-val-dir-018` | -n parent=0 | clean | 300 | 1 | A folder of 210000 names, whose hash index has two levels of nodes |
| `xfs-val-log-066` | then xfs_admin -U | clean | 300 | 1 | A log that a tool formatted at cycle 2 |
| `xfs-val-4k-dirblk` | -n size=8192 | clean | 300 | 1 | Directory blocks of two filesystem blocks in block, leaf and node form, one split over extents |
| `xfs-val-super-013` | -m crc=0 -i size=256 | clean | 300 | 1 | 256-byte inodes (v4 only) |
| `xfs-val-super-018` | -m metadir=0,uquota,gquota,pquota | clean | 300 | 1 | The quota inodes in the superblock, no metadata directory |
| `xfs-val-inode-005` | -m bigtime=0 | clean | 300 | 1 | Old timestamps on v3 inodes |
| `xfs-val-4k-no-parent` | -n parent=0 | clean | 300 | 4 | No parent pointers: symlinks and short forks with their whole room |
| `xfs-val-4k-upgraded` | made with bigtime=0,nrext64=0, then xfs_admin -O | clean | 300 | 2 | Inodes of both forms beside each other after a feature was turned on |
| `xfs-val-super-022` | -m crc=1 with xfsprogs 3.1.11-g906b762f, written by Linux 7.3 | clean | 300 | 1 | v5 without file types in directories |
| `xfs-val-ag-003` | -n parent=0; field edit | clean (edited) | 300 | 1 | Orphans without a name on the unlinked lists; xfs_repair moves them to lost+found |
| `xfs-val-log-062` | -m metadir=1 -r rtdev=; xfs_growfs -R, then the cut | dirty log | 300+96 | 1 | A grown realtime section that only the log knows |
| `xfs-val-super-023` | field edits of every superblock | clean (edited) | 300 | 1 | v5 whose file type bit is the v4 one |
| `xfs-val-super-008` | xfs_admin -U after the format | clean | 300 | 1 | A changed UUID: metadata keeps the old one in sb_meta_uuid |
| `xfs-val-4k-label12` | -L of 12 bytes, some above 0x7f; -i maxpct=0 | clean | 300 | 2 | A label that fills its field and is not ASCII, no limit on inode space |
| `xfs-val-4k-ci` | -n version=ci | clean | 300 | 2 | ASCII case-insensitive names on v5: block, leaf and node form, bytes above 0x7f, parent pointers |
| `xfs-val-4k-v4` | -m crc=0 -l size=854b -n ftype=0 -i size=512 | clean | 300 | 8 | Version 4: every structure without checksums, v2 inodes, directory entries without a type |
| `xfs-val-super-006` | -m crc=0 -n ftype=1 -i align=1,projid32bit=0,attr=2 -l lazy-count=0 -d su=64k,sw=2 -s size=4096 | clean | 600 | 1 | Version 4 feature bits that are off in xfs-val-4k-v4 |
| `xfs-val-512-v4` | -m crc=0 -b size=512; mount with usrquota | clean | 300 | 3 | 512-byte blocks: the smallest tree and attribute blocks, symlinks of two blocks |
| `xfs-val-4k-v4-rt` | -m crc=0 -r rtdev=,extsize=4096; field edit of a link's size | clean (edited) | 300+64 | 2 | Version 4 with a realtime device: an extent tree of a realtime file, and links with bytes that a careless reader takes for more |
| `xfs-val-super-005` | -m crc=0 -s size=1024 -i attr=1 | clean | 300 | 1 | The fixed attribute fork offset |
| `xfs-val-log-015` | -m crc=0 -l version=1 | clean | 300 | 1 | Version 1 log records; no attribute, so the version bit stays clear |
| `xfs-val-inode-015` | -m crc=0; field edits | clean (edited) | 300 | 1 | v4 inodes with v1 cores, DMAPI fields, flush counters |
| `xfs-val-inode-001` | -m crc=0 with xfsprogs 1.3.0, written by Linux 2.6.12 | clean | 300 | 1 | Version 1 inodes written by a driver of their time |
| `xfs-val-4k-quota` | -m metadir=1; mounts with uquota,gquota,pquota | clean | 300 | 1 | Dquots of the three types in the metadata directory: limits, timers, holes, large ids |
| `xfs-val-realtime-002` | -m metadir=0 -r rtdev=,extsize=4096 | clean | 300+64 | 1 | The realtime device without groups: bitmap and summary files without headers |
| `xfs-val-realtime-001` | -m metadir=0 -r rtdev=,extsize=28k, a size that is no multiple | clean | 300+64 | 1 | Realtime extents of seven blocks, a tail that no extent uses |
| `xfs-val-realtime-003` | -m metadir=1 -r rtdev=,rgsize=8796093018112 | clean | 1500+64 | 1 | A realtime group size of 2^31-1 blocks: a bitmap of 259 MiB on the data device, which must leave every AG room |
| `xfs-val-realtime-004` | -m metadir=1 -r rtdev=; xfs_admin -U | clean | 300+64 | 1 | The realtime superblock after a UUID change |
| `xfs-val-zoned-001` | -r zoned=1,rtdev= on an ordinary disk | clean | 300+1280 | 1 | A zoned realtime device: groups as zones, no bitmap, used block counters, zone gaps off |
| `xfs-val-zoned-002` | -r rtdev= on a null_blk with zone capacity below its size, in the VM, then copied to an ordinary disk | clean | 300+256 | 1 | Zones with a gap |
| `xfs-val-4k-zoned-internal` | -r zoned=1 on one device | clean | 1600 | 2 | The realtime section behind the data section of one device; five groups |
| `xfs-val-log-001` | -l logdev=,size=64m -r rtdev= | clean | 300+64+64 | 1 | A log on its own device, beside a realtime device |
| `xfs-val-log-002` | -l su=256k | clean | 300 | 1 | The largest log stripe unit |
| `xfs-val-log-039` | --unsupported -l size=2038m -d agcount=1 (sparse) | clean | 4096 | 1 | The largest log (almost all zero) |
| `xfs-val-log-007` | a log written round once; the last mount's unmount record ends the ring | clean | 300 | 1 | Head at the wrap point of a clean log full of older cycles |
| `xfs-val-log-057` | mkfs.xfs 3.2.4 -l su=64k | clean | 300 | 1 | An unmount record longer than its h_size |
| `xfs-val-log-005` | $EDIT log-zero | clean (edited) | 300 | 1 | A log of zeros |
| `xfs-val-log-016` | field edits of the clean log's unmount record | clean (edited) | 300 | 1 | A header without a UUID and format |
| `xfs-val-4k-dirty` | fsync, then the VM is cut off | dirty log | 300 | 4 | A small dirty log: buffers of the common types, inodes, inode creation |
| `xfs-val-log-020` | -n size=65536,parent=0 | dirty log | 300 | 1 | One checkpoint over several records with a folder block of 64 KiB in 257 regions |
| `xfs-val-4k-dirty-many` | many transactions, then the cut | dirty log | 300 | 3 | Checkpoints over several records, relogged and cancelled buffers, large directories and attributes in the log |
| `xfs-val-4k-dirty-wrapped` | --unsupported -l size=2001b; many transactions, then the cut | dirty log | 300 | 2 | A dirty log over the end of the ring, a record over the end |
| `xfs-val-log-010` | --unsupported -l size=2001b; the cut where the last record ends the ring | dirty log | 300 | 1 | A dirty log whose first and last block carry one cycle |
| `xfs-val-4k-dirty-256k` | mount with logbsize=256k, large checkpoints | dirty log | 300 | 1 | Records with extended headers, at the largest size |
| `xfs-val-log-041` | -n size=65536; mount with logbsize=16k; the cut after directory changes | dirty log | 300 | 1 | A 64 KiB directory block as one region over more than two records |
| `xfs-val-log-032` | -m crc=0 -n ftype=0, written by Linux 3.10; mount with uquota; xfs_quota off, then the cut | dirty log | 300 | 1 | Quotaoff items: no driver of today writes them |
| `xfs-val-log-012` | -l logdev=; the cut | dirty log | 300+64 | 1 | A dirty log on its own device |
| `xfs-val-log-055` | xfs_admin -U, then the cut | dirty log | 300 | 1 | Record headers with the new UUID, metadata with the old one; one checkpoint in one record |
| `xfs-val-log-060` | xfs_growfs, then the cut | dirty log | 400 | 1 | A grown volume whose new AG count is in the log alone |
| `xfs-val-realtime-007` | -m metadir=0 -r rtdev=; the cut | dirty log | 300+64 | 1 | Bitmap and summary buffers without headers |
| `xfs-val-log-056` | -m metadir=1,rmapbt=1,reflink=1 -r rtdev=; the cut | dirty log | 300+64 | 1 | Realtime items and buffers with headers |
| `xfs-val-log-037` | a debugger break between an intent and its done item | dirty log | 300 | 1 | Unfinished intents the driver left: extent free, reverse map, refcount, block map, attribute, exchange |
| `xfs-val-4k-dirty-32bit` | records in the 32-bit layout, $EDIT log-append | dirty log (edited) | 300 | 2 | Items with the sizes of a 32-bit kernel |
| `xfs-val-4k-log-append` | $EDIT log-append | dirty log (edited) | 300 | 4 | One transaction with unusual ops: reserved bytes, ops of other transactions, odd flags |
| `xfs-val-log-028` | -m crc=0; $EDIT log-append | dirty log (edited) | 300 | 1 | v2 inode items against the flush counter of the inode on the disk |
| `xfs-val-4k-log-append-done` | $EDIT log-append | dirty log (edited) | 300 | 1 | Intents with their done item, a done item alone: recovery has nothing to finish |
| `xfs-val-4k-log-append-maps` | $EDIT log-append | dirty log (edited) | 300 | 1 | Reverse map, refcount, block map and exchange intents that recovery finishes |
| `xfs-val-4k-log-append-xattrs` | sb LOG_XATTRS set, $EDIT log-append | dirty log (edited) | 300 | 1 | Logged attribute operations |
| `xfs-val-dir-028` | --unsupported -m finobt=0,rmapbt=0,reflink=0 -n size=8192 | clean | 128 | 1 | A folder block in two extents that do not touch |
| `xfs-val-log-088` | $EDIT log-append | dirty log (edited) | 300 | 1 | An unmount op between those of a transaction |
| `xfs-val-log-022` | $EDIT log-append | dirty log (edited) | 300 | 1 | Buffer and inode items against a newer block on the disk, unknown types, reserved fields |
| `xfs-val-log-061` | $EDIT log-append | dirty log (edited) | 300 | 1 | A buffer item against a newer block that carries another UUID |
| `xfs-val-log-011` | a dirty log with the last record damaged | dirty log (edited) | 300 | 1 | A torn write at the head |
| `xfs-val-log-059` | a dirty log with the tail record damaged | dirty log (edited) | 300 | 1 | An overwritten tail |
| `xfs-val-log-058` | a dirty wrapped log with a hole | dirty log (edited) | 300 | 1 | A record that was never written between others |
| `xfs-val-log-017` | a dirty log with checksums over the other header size | dirty log (edited) | 300 | 1 | The checksum an older 32-bit writer computed |
| `xfs-val-log-003` | field edits, several fields that do not overlap | clean (edited) | 300 | 1 | Reserved and unused superblock and AG header fields, the LOG_XATTRS bit on a clean log |
| `xfs-val-4k-edit-attr` | field edits | clean (edited) | 300 | 4 | Attribute forms no writer of today leaves |
| `xfs-val-4k-edit-inode` | field edits | clean (edited) | 300 | 2 | Inode fields at their limits |
| `xfs-val-4k-edit-attr-fixed` | field edits | clean (edited) | 300 | 2 | The forms of `xfs-val-4k-edit-attr` that xfs_repair changes |
| `xfs-val-4k-dirty-small-fields` | see its design | see its design | 300 | 2 | A dirty log with inodes in the older fields: times in seconds and nanoseconds, small extent counters; and the extent list and the tree root of a file as the log holds them. |
| `xfs-val-4k-dirty-v4-log1` | see its design | see its design | 300 | 2 | A version 4 volume with a dirty version 1 log: records of one header block that are not filled up to 512 bytes, and a new chunk of inodes logged as buffers. |
| `xfs-val-4k-leftovers` | see its design | see its design | 300 | 5 | What the driver leaves behind the live part of an inode: a removed attribute, an old extent record, the end of an older link target. Also a file with data at 16 TiB, and two names that differ only by case. |
| `xfs-val-4k-log-append-reuse` | see its design | see its design | 300 | 2 | A dirty log with a logged block that was freed and is a file's data now, and with a pending intent that maps an unwritten extent. |
| `xfs-val-4k-log-append-rt` | see its design | see its design | 300 | 2 | A dirty log with items for realtime files on a volume with realtime groups: intents that are done and a change of mode behind them, a change of an extent map and an exchange of two files that are open. |
| `xfs-val-4k-many-links` | see its design | see its design | 300 | 1 | A file with 65536 names, one more than 16 bits hold, and an access list of the most entries that a value of 65536 bytes takes; the log is the smallest that mkfs.xfs takes for the volume. |
| `xfs-val-4k-rtgroups-odd` | see its design | see its design | 300 | 2 | Three realtime groups of 12288 blocks, which is no power of two, with file data in a group above 0; and a realtime file whose attributes lie in blocks of the data device. |
| `xfs-val-ag-006` | see its design | see its design | 133 | 1 | A file system shorter than its image: mkfs.xfs left out a last group below 16 MiB, so 5 MiB behind the file system belong to no group. |
| `xfs-val-dir-026` | see its design | see its design | 300 | 1 | A folder with a data block in its middle that holds no entry: one unused region, as a removal leaves it that has no space to free the block. |
| `xfs-val-dir-031` | see its design | see its design | 300 | 1 | A volume without case in its names (ASCII), with a folder that holds both a and A. |
| `xfs-val-dir-052` | see its design | see its design | 300 | 1 | A folder of two data blocks (8192 bytes) and a leaf block has di_size 4095, which is not the end of its last block. |
| `xfs-val-dir-053` | see its design | see its design | 5T | 1 | A folder held in its inode with 8-byte inode numbers, where the top byte of the number of one entry is 1. |
| `xfs-val-dir-054` | see its design | see its design | 300 | 1 | Type bytes of 0 (unknown) in a folder in the inode and in a folder of one block, on a volume with type bytes. |
| `xfs-val-extent-013` | see its design | see its design | 300 | 1 | Three forms made by a field edit on a volume without reverse map and parent pointers: a device number with bits that Linux drops, two attributes of one name of which one is unfinished, and an extent whose end passes block 2^54. |
| `xfs-val-extent-027` | see its design | see its design | 300 | 1 | Past form: a version 4 volume without the bit for unwritten extents (EXTFLGBIT 0x1000 of sb_versionnum), the default of mkfs.xfs 1.1.0 to 1.3.0: no extent record carries that state. |
| `xfs-val-inode-019` | see its design | see its design | 300 | 1 | Break 0 of XFS-VAL-INODE-019. The link count of a file is 2147483648, one more than XFS allows. |
| `xfs-val-inode-020` | see its design | see its design | 300 | 1 | Break 0 of XFS-VAL-INODE-020. The nanoseconds of the file's modification time are 4294967295, and the format allows less than 1000000000. |
| `xfs-val-inode-027` | see its design | see its design | 512 | 1 | Break 0 of XFS-VAL-INODE-027. The volume breaks this rule: The METADIR incompat bit (0x100 of sb_features_incompat) is set only on a v5 (CRC) superblock. |
| `xfs-val-inode-030` | see its design | see its design | 300 | 1 | The extent record of a folder of one block has the mark "never written" (bit 63 of its first word). |
| `xfs-val-inode-031` | see its design | see its design | 300 | 1 | Past form: a version 5 volume whose inodes have a flush counter other than 0 in bytes 30 and 31, as Linux 3.10 wrote them; today these bytes belong to the 64-bit extent count or have to be 0. |
| `xfs-val-log-064` | see its design | see its design | 300 | 1 | A version 4 volume moved to log version 2 by xfs_admin and not mounted since: the log still holds version 1 records. |
| `xfs-val-log-065` | see its design | see its design | 300 | 1 | A small dirty log written with 64 KiB log buffers: every record has two header blocks, though its data would do with one. |
| `xfs-val-log-155` | see its design | see its design | 300 | 1 | A v4 log whose cycle number wrapped from 0xFFFFFFFF to 0: the clean log is set to cycle 0xFFFFFFFF; the driver logs 4092 time changes of the subject, each forced to the disk, and unmounts 2 blocks before the log's end (the driver itself oopses when its cycle wraps); a transaction that frees the subject's extent fills the last 2 blocks, and its commit record is at block 0 with cycle 0. The driver takes the log for totally zeroed and replays nothing. It replaces XFS-VAL-LOG-050 (round 11), whose disk held no wrap. |
| `xfs-val-log-157` | see its design | see its design | 300 | 1 | A clean log whose last record is as a big-endian machine writes it. |
| `xfs-val-realtime-008` | see its design | see its design | 300 | 1 | A realtime file cut down inside its last realtime extent of 64 KiB: one written record and one unwritten record behind the end share the extent. |
| `xfs-val-special-004` | see its design | see its design | 300 | 1 | A FIFO with a link count of 0 that still has its name, on an unlinked list of an allocation group, on a volume with a clean log. |
| `xfs-val-super-025` | see its design | see its design | 130944K | 1 | Break 0 of XFS-VAL-SUPER-025. The superblock has an unknown read-only compatible feature. |
| `xfs-val-super-031` | see its design | see its design | 300 | 1 | A version 4 superblock without ATTRBIT (0x0010 of sb_versionnum), while a file has the attribute user.one. |
| `xfs-val-super-032` | see its design | see its design | 128 | 1 | A version 4 superblock whose sb_features2 and sb_bad_features2 are 0x200 (FTYPE), while MOREBITSBIT, which makes the word count, is clear; the folders have no type bytes. |
| `xfs-val-xattr-023` | see its design | see its design | 128 | 1 | An attribute value of three blocks that lie apart, on a volume whose free blocks are all single. |
| `xfs-val-xattr-025` | see its design | see its design | 300 | 1 | 255 attributes in the inode, the most that the one-byte count holds. |
| `xfs-val-xattr-004` | -i size=1024; one field edit | clean (edited) | 300 | 0 | 1024-byte inodes; an attribute of the largest name and value the short form takes |
| `xfs-val-1k-bmap` | see its design | see its design | 300 | 0 | A fragmented file on 1 KiB blocks: an extent tree of three levels. |

## Left out

- By writer: no case needs Windows, macOS, DOS or NetBSD as its writer; IRIX forms are made by field edits.

## Cases by fixture

- `xfs-val-4k-default`: VAL-ACL-001, VAL-ACL-002, VAL-ACL-005, VAL-DIR-004, VAL-DIR-006, VAL-DIR-008, VAL-DIR-009, VAL-DIR-014, VAL-DIR-016, VAL-DIR-021, VAL-DIR-023, VAL-DIR-025, VAL-EXTENT-001, VAL-EXTENT-002, VAL-EXTENT-006, VAL-EXTENT-007, VAL-EXTENT-008, VAL-INOBT-001, VAL-INODE-002, VAL-INODE-004, VAL-INODE-007, VAL-INODE-008, VAL-INODE-010, VAL-INODE-014, VAL-LOG-006, VAL-SPECIAL-001, VAL-SPECIAL-002, VAL-SPECIAL-003, VAL-SUPER-004, VAL-SYMLINK-004, VAL-XATTR-002, VAL-XATTR-003, VAL-XATTR-006, VAL-XATTR-007, VAL-XATTR-009, VAL-XATTR-012, VAL-XATTR-015, VAL-XATTR-016, VAL-XATTR-021, VAL-XATTR-022, VAL-XATTR-028
- `xfs-val-4k-plain-forms`: VAL-DIR-020, VAL-XATTR-005
- `xfs-val-4k-attr-dir`: VAL-DIR-010, VAL-DIR-011, VAL-DIR-015, VAL-DIR-017, VAL-DIR-019, VAL-DIR-027, VAL-XATTR-018, VAL-XATTR-019, VAL-XATTR-024
- `xfs-val-4k-bmap`: VAL-EXTENT-009, VAL-EXTENT-010, VAL-EXTENT-011
- `xfs-val-ag-009`: VAL-AG-009
- `xfs-val-inobt-003`: VAL-INOBT-003, VAL-INOBT-005
- `xfs-val-ag-001`: VAL-AG-001
- `xfs-val-ag-005`: VAL-AG-005
- `xfs-val-1k-huge`: VAL-DIR-002, VAL-DIR-003, VAL-DIR-024
- `xfs-val-extent-003`: VAL-EXTENT-003
- `xfs-val-4k-stripe`: VAL-INOBT-004
- `xfs-val-super-012`: VAL-SUPER-012
- `xfs-val-super-011`: VAL-SUPER-011
- `xfs-val-1k-blocks`: VAL-SUPER-010, VAL-SYMLINK-002, VAL-SYMLINK-005
- `xfs-val-dir-018`: VAL-DIR-018
- `xfs-val-log-066`: VAL-LOG-066
- `xfs-val-4k-dirblk`: VAL-DIR-012
- `xfs-val-super-013`: VAL-SUPER-013
- `xfs-val-super-018`: VAL-SUPER-018
- `xfs-val-inode-005`: VAL-INODE-005
- `xfs-val-4k-no-parent`: VAL-DIR-005, VAL-EXTENT-004, VAL-SYMLINK-001, VAL-SYMLINK-006
- `xfs-val-4k-upgraded`: VAL-INODE-011, VAL-INODE-012
- `xfs-val-super-022`: VAL-SUPER-022
- `xfs-val-ag-003`: VAL-AG-003
- `xfs-val-log-062`: VAL-LOG-062
- `xfs-val-super-023`: VAL-SUPER-023
- `xfs-val-super-008`: VAL-SUPER-008
- `xfs-val-4k-label12`: VAL-SUPER-014, VAL-SUPER-019
- `xfs-val-4k-ci`: VAL-DIR-022, VAL-DIR-030
- `xfs-val-4k-v4`: VAL-ACL-003, VAL-DIR-001, VAL-DIR-007, VAL-DIR-013, VAL-EXTENT-005, VAL-SUPER-003, VAL-XATTR-008, VAL-XATTR-020
- `xfs-val-super-006`: VAL-SUPER-006
- `xfs-val-512-v4`: VAL-SUPER-009, VAL-SYMLINK-003, VAL-XATTR-017
- `xfs-val-4k-v4-rt`: VAL-EXTENT-015, VAL-INODE-013
- `xfs-val-super-005`: VAL-SUPER-005
- `xfs-val-log-015`: VAL-LOG-015
- `xfs-val-inode-015`: VAL-INODE-015
- `xfs-val-inode-001`: VAL-INODE-001
- `xfs-val-4k-quota`: VAL-SUPER-002
- `xfs-val-realtime-002`: VAL-REALTIME-002
- `xfs-val-realtime-001`: VAL-REALTIME-001
- `xfs-val-realtime-003`: VAL-REALTIME-003
- `xfs-val-realtime-004`: VAL-REALTIME-004
- `xfs-val-zoned-001`: VAL-ZONED-001
- `xfs-val-zoned-002`: VAL-ZONED-002
- `xfs-val-4k-zoned-internal`: VAL-ZONED-003, VAL-ZONED-004
- `xfs-val-log-001`: VAL-LOG-001
- `xfs-val-log-002`: VAL-LOG-002
- `xfs-val-log-039`: VAL-LOG-039
- `xfs-val-log-007`: VAL-LOG-007
- `xfs-val-log-057`: VAL-LOG-057
- `xfs-val-log-005`: VAL-LOG-005
- `xfs-val-log-016`: VAL-LOG-016
- `xfs-val-4k-dirty`: VAL-LOG-008, VAL-LOG-024, VAL-LOG-025, VAL-LOG-029
- `xfs-val-log-020`: VAL-LOG-020
- `xfs-val-4k-dirty-many`: VAL-LOG-038, VAL-LOG-044, VAL-LOG-047
- `xfs-val-4k-dirty-wrapped`: VAL-LOG-009, VAL-LOG-040
- `xfs-val-log-010`: VAL-LOG-010
- `xfs-val-4k-dirty-256k`: VAL-LOG-014
- `xfs-val-log-041`: VAL-LOG-041
- `xfs-val-log-032`: VAL-LOG-032
- `xfs-val-log-012`: VAL-LOG-012
- `xfs-val-log-055`: VAL-LOG-055
- `xfs-val-log-060`: VAL-LOG-060
- `xfs-val-realtime-007`: VAL-REALTIME-007
- `xfs-val-log-056`: VAL-LOG-056
- `xfs-val-log-037`: VAL-LOG-037
- `xfs-val-4k-dirty-32bit`: VAL-LOG-034, VAL-LOG-045
- `xfs-val-4k-log-append`: VAL-LOG-018, VAL-LOG-019, VAL-LOG-042, VAL-LOG-156
- `xfs-val-log-028`: VAL-LOG-028
- `xfs-val-4k-log-append-done`: VAL-LOG-051
- `xfs-val-4k-log-append-maps`: VAL-LOG-035
- `xfs-val-4k-log-append-xattrs`: VAL-LOG-036
- `xfs-val-dir-028`: VAL-DIR-028
- `xfs-val-log-088`: VAL-LOG-088
- `xfs-val-log-022`: VAL-LOG-022
- `xfs-val-log-061`: VAL-LOG-061
- `xfs-val-log-011`: VAL-LOG-011
- `xfs-val-log-059`: VAL-LOG-059
- `xfs-val-log-058`: VAL-LOG-058
- `xfs-val-log-017`: VAL-LOG-017
- `xfs-val-log-003`: VAL-LOG-003
- `xfs-val-4k-edit-attr`: VAL-ACL-008, VAL-XATTR-001, VAL-XATTR-011, VAL-XATTR-044
- `xfs-val-4k-edit-inode`: VAL-INODE-006, VAL-INODE-009
- `xfs-val-4k-edit-attr-fixed`: VAL-ACL-004, VAL-XATTR-013
- `xfs-val-4k-dirty-small-fields`: VAL-LOG-023, VAL-LOG-027
- `xfs-val-4k-dirty-v4-log1`: VAL-LOG-053, VAL-LOG-063
- `xfs-val-4k-leftovers`: VAL-DIR-032, VAL-EXTENT-014, VAL-EXTENT-028, VAL-SYMLINK-007, VAL-XATTR-045
- `xfs-val-4k-log-append-reuse`: VAL-LOG-067, VAL-LOG-068
- `xfs-val-4k-log-append-rt`: VAL-LOG-049, VAL-LOG-054
- `xfs-val-4k-many-links`: VAL-INODE-003
- `xfs-val-4k-rtgroups-odd`: VAL-REALTIME-009, VAL-XATTR-026
- `xfs-val-ag-006`: VAL-AG-006
- `xfs-val-dir-026`: VAL-DIR-026
- `xfs-val-dir-031`: VAL-DIR-031
- `xfs-val-dir-052`: VAL-DIR-052
- `xfs-val-dir-053`: VAL-DIR-053
- `xfs-val-dir-054`: VAL-DIR-054
- `xfs-val-extent-013`: VAL-EXTENT-013
- `xfs-val-extent-027`: VAL-EXTENT-027
- `xfs-val-inode-019`: VAL-INODE-019
- `xfs-val-inode-020`: VAL-INODE-020
- `xfs-val-inode-027`: VAL-INODE-027
- `xfs-val-inode-030`: VAL-INODE-030
- `xfs-val-inode-031`: VAL-INODE-031
- `xfs-val-log-064`: VAL-LOG-064
- `xfs-val-log-065`: VAL-LOG-065
- `xfs-val-log-155`: VAL-LOG-155
- `xfs-val-log-157`: VAL-LOG-157
- `xfs-val-realtime-008`: VAL-REALTIME-008
- `xfs-val-special-004`: VAL-SPECIAL-004
- `xfs-val-super-025`: VAL-SUPER-025
- `xfs-val-super-031`: VAL-SUPER-031
- `xfs-val-super-032`: VAL-SUPER-032
- `xfs-val-xattr-023`: VAL-XATTR-023
- `xfs-val-xattr-025`: VAL-XATTR-025

## Broken cases

One case, one image: `designs/<case in lower case>.json`. 33 cases, 33 with a design.

- **No image holds two broken cases.** `xfs_repair` gives one verdict for a volume, and a mount one refusal or shutdown: with two, one that
  nobody notices would pass for noticed.
- **Small bases**: the volume and its log as small as the form allows (`size=64m`, `-l size=9m`).

| Area | Cases | Designs |
|---|---|---|
| ACL | 1 | 1 |
| DIR | 8 | 8 |
| EXTENT | 3 | 3 |
| INODE | 5 | 5 |
| LOG | 3 | 3 |
| REALTIME | 1 | 1 |
| SUPER | 7 | 7 |
| SYMLINK | 1 | 1 |
| XATTR | 4 | 4 |

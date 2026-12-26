# XFS: cases and breaks no fixture holds

Every live case and break without an image of its own, with the reason. A person reviews this list (corpus-build, "Done means").
The breaks come from [break-table.tsv](break-table.tsv), which has what Linux and each careless reader do with every one of them;
  [break-decisions.tsv](break-decisions.tsv) has the verdicts by hand.

## Cases

- XFS-ATTR-059: more than about 1 GiB of data: attribute values of 64 KiB each in 32767 extents and more.
- XFS-BMAP-019: more than about 1 GiB of metadata: the maximum height needs a file of billions of extents.
- XFS-BMAP-034: a block number of 2^43 needs a volume of 8 PiB or more; the largest VHDX holds 64 TiB.
- XFS-DIR-033: 127000 to 254000 names in one folder, as folder blocks have at least 4096 bytes; the attribute tree of xfs-4k-attr-dir has two levels,
  in the same tree code.
- XFS-DIR-106: 127000 to 254000 names in one folder, as folder blocks have at least 4096 bytes.
- XFS-INOBT-030: 465000 inodes, 240 MB of inode blocks; no reader of files meets the third level.
- XFS-RMAP-006: more than about 1 GiB of metadata: the maximum height needs millions of reverse map records.

## Forms of a case, where another form of it is held

- XFS-AG-009, `agf.fl_full`: only an edit fills the list.
- XFS-SB-051, `sb.imax_pct=100`: the largest percentage: only a writer reads it.

The records ask for each of these forms too, and the case is held by another one. The records stay as they are; the reason stands with each.

- XFS-AG-006 (held by xfs-4k-trees): `agf.bno_level_max=3`; a free space tree of three levels needs tens of thousands of free pieces in one group of 4
  KiB blocks.
- XFS-ALLOC-008 (held by xfs-4k-trees): `bnobt.leaf_full & bnobt.levels_max>=2 & sb.blocksize=1024`; a full leaf below a root on 1 KiB blocks, which
  only the order of many frees gives; the 4 KiB form is held.
- XFS-BMAP-036 (held by xfs-4k-bmap): `data.levels=4`; four levels need more than 60,000 extents, a file of tens of megabytes.
- XFS-INOBT-007 (held by xfs-4k-short-ag): `inobt.holemask.0x8000`, `inobt.holemask.0xaaaa`; an edit of a mask alone contradicts the counts, the free
  inode tree and the reverse map; all of them would have to be written by hand.
- XFS-LOG-070 (held by xfs-4k-dirty): `log.state=dirty & log.inode.field.abroot>0`; a logged root of an attribute fork that is a tree needs a crash
  right after an attribute fork has become a tree.
- XFS-LOG-071 (held by xfs-4k-dirty-swapext): `log.state=dirty & log.inode.field.aowner>0`; only an exchange of attribute forks logs that field, and
  no program asks the driver for one.
- XFS-LOG-108 (held by xfs-4k-log-max): `log.blocks=2097152 & sb.blocksize=1024`; no field or place differs from the largest log on 4 KiB blocks; the
  disk was dropped on 2026-12-24.
- XFS-LOG-109 (held by xfs-4k-log-min): `sb.version=4 & sb.logblocks=854`; no field or place differs from the smallest log of version 5; the disk was
  dropped on 2026-12-24.
- XFS-RT-040 (held by xfs-4k-rtgroups): `rt.refcount.refcount_max=4294967295`; a count of 4294967295 owners is only an edit that no reverse map agrees
  with, and a reader does not ask the counts.
- XFS-SB-078 (held by xfs-4k-edit-ro-compat): `sb.ro_compat.unknown_0x80000000`; the same unknown feature as the bit that is held, which every reader
  tests in one comparison; the disk was dropped on 2026-12-24.
- XFS-ZONED-004 (held by xfs-4k-zoned): `sb.incompat.zoned & sb.rtreserved>0`; the reserve only lowers the free space that a tool reports; the disk
  was dropped on 2026-12-24.
- XFS-DIR-046 (held by xfs-4k-default): a folder with a link count of 65535 or 65536; it takes as many subfolders, over 65,000 inodes for each of the
  two; xfs-4k-many-links has a file with 65536 names.

## Small gaps of the blind reading, looked at and closed

Two blind readings of the sources (2026-12-24) named these forms too. None is on a disk, for the reason that stands with it.

- XFS-ATTR-025, `firstused` stored as 0 for 65536 on 64 KiB blocks: only a program that checks the field can trip over it, and the mistake it makes,
  to call an empty leaf damaged, shows at 4 KiB already.
- XFS-INODE-001, no birth time in a version 2 inode: the views hold no birth time.
- XFS-SB-006, inode chunks off the cluster boundary on version 4 (`align=0`): the inode number gives the block and the place in it; a wrong cluster
  gives the same place.
- XFS-SB-065, feature bits only in `sb_bad_features2`: they rule counters and how the driver writes attributes, nothing that a reader of files shows.
- XFS-INV-SB-029, impossible free space counters with a clean log: nothing that a reader of files returns differs, which is why the rule is retired.
- leftover upper halves of project ids without the feature bit: Linux reads both halves without asking for the bit.
- XFS-LOG-151, a cancel for the same first block but another length: a program that counts cancels and goes in order drops the cancel before the
  block's new contents come, whatever the length; one that does not already fails on XFS-LOG-100 and XFS-LOG-151.

## Breaks that need a zoned device (4)

The break lies in what the device says about its zones, and an image is a file. The kernel of the VM has null_blk with zones, so they can be tried
  there, but not stored.

- XFS-INV-ZONED-013-0
- XFS-INV-ZONED-016-0
- XFS-INV-ZONED-020-0
- XFS-INV-ZONED-023-0

## Breaks that no reader of files can get wrong (79)

Linux refuses or fails, and no other reader shows anything wrong: one that makes none of the checks still gives the right names, data and attributes.
  Only a checker or a writer meets the break.

- XFS-INV-AG-007-0: the crash is the proof's own reader, which walks the tree of inodes; files and folders are right for a reader that goes by inode
  numbers.
- XFS-INV-ATTR-029-0: Linux refuses the search by hash; a reader without the check finds every attribute, in the list and by hash, because it tells a
  node from a leaf by the magic.
- XFS-INV-BMAP-004-0: a reader that takes the attributes of the inode and what follows for extents finds none that lies in the file: the data stays
  right, and Linux alone refuses the inode; LOG-112 has the same check with other data.
- XFS-INV-BMAP-008-0: the place of the attribute fork: INODE-011 and INV-DIR-023 show the same rule with wrong data.
- XFS-INV-BMAP-024-0: right data for a reader that takes the level from the tree's root and counts down; one that takes it from each block (as GRUB
  does) looks outside the disk and gets an error, and no wrong data.
- XFS-INV-DIR-017-0: Linux refuses the search by hash; a reader without the check finds every name, in the list and by hash.
- XFS-INV-DIR-019-0: Linux refuses the search by hash; a reader without the check finds every name, in the list and by hash, because it tells a node
  from a leaf by the magic.
- XFS-INV-DIR-020-0: Linux refuses the search by hash; a reader without the check finds every name, in the list and by hash, because it tells a node
  from a leaf by the magic.
- XFS-INV-INOBT-013-0: as AG-007: only the proof's own reader walks the tree of inodes; files and folders are right for a reader that goes by inode
  numbers.
- XFS-INV-INOBT-042-0: as AG-007: only the proof's own reader walks the tree of inodes; files and folders are right for a reader that goes by inode
  numbers.
- XFS-INV-INODE-008-0: the place of the attribute fork: INODE-011 and INV-DIR-023 show the same rule with wrong data.
- XFS-INV-INODE-048-0: without a place of the attributes the inode has none, whatever the field for their form says; Linux alone refuses the inode for
  it.
- XFS-INV-INODE-126-0: readers return the right data; Linux shuts the volume down when it opens the file, and the view cannot be taken.
- XFS-INV-RT-031-0: only a reader that needs the realtime bitmap meets it; without it all data is right.
- XFS-INV-SB-107-0: the root number leads to another sound folder: Linux and every reader show that folder, and nothing tells right from wrong.
- XFS-INV-SPECIAL-004-0: the size of a device: Linux shows 0, a reader that shows the field shows 4096, and no file is read by it.
- XFS-INV-SB-038-1: every reader stops at a later check; the first break of the rule shows the lost names.
- Without a remark: XFS-INV-AG-003-0, XFS-INV-AG-008-0, XFS-INV-AG-043-0, XFS-INV-AG-045-0, XFS-INV-ALLOC-025-0, XFS-INV-ATTR-037-0,
  XFS-INV-BMAP-026-0, XFS-INV-BMAP-034-0, XFS-INV-DIR-036-0, XFS-INV-INOBT-004-0, XFS-INV-INOBT-035-0, XFS-INV-INODE-022-0, XFS-INV-INODE-037-0,
  XFS-INV-INODE-038-0, XFS-INV-INODE-044-0, XFS-INV-LOG-002-0, XFS-INV-LOG-003-0, XFS-INV-LOG-004-0, XFS-INV-LOG-015-0, XFS-INV-LOG-016-0,
  XFS-INV-LOG-018-0, XFS-INV-LOG-019-0, XFS-INV-LOG-030-0, XFS-INV-LOG-037-0, XFS-INV-LOG-038-0, XFS-INV-LOG-039-0, XFS-INV-LOG-064-0,
  XFS-INV-LOG-075-0, XFS-INV-LOG-076-0, XFS-INV-LOG-080-0, XFS-INV-LOG-088-0, XFS-INV-LOG-092-0, XFS-INV-LOG-101-0, XFS-INV-LOG-107-0,
  XFS-INV-LOG-115-0, XFS-INV-LOG-143-0, XFS-INV-LOG-148-0, XFS-INV-LOG-149-0, XFS-INV-LOG-153-0, XFS-INV-LOG-154-0, XFS-INV-METADIR-004-0,
  XFS-INV-METADIR-029-0, XFS-INV-METADIR-047-0, XFS-INV-METADIR-050-0, XFS-INV-METADIR-082-0, XFS-INV-PPTR-004-0, XFS-INV-QUOTA-005-0,
  XFS-INV-QUOTA-048-0, XFS-INV-RT-006-0, XFS-INV-RT-008-0, XFS-INV-RT-010-0, XFS-INV-RT-037-0, XFS-INV-SB-006-0, XFS-INV-SB-017-0, XFS-INV-SB-040-0,
  XFS-INV-SB-049-0, XFS-INV-SB-065-0, XFS-INV-SB-069-0, XFS-INV-SB-080-0, XFS-INV-SYMLINK-011-0, XFS-INV-ZONED-011-0, XFS-INV-ATTR-001-4.

## Breaks that nobody notices and that change nothing (38)

Linux and every other reader give the right names, data and attributes. Only a checker or a writer meets the break.

- XFS-INV-AG-030-0, XFS-INV-ALLOC-017-0, XFS-INV-ATTR-045-0, XFS-INV-DIR-006-0, XFS-INV-DIR-014-0, XFS-INV-DIR-052-0, XFS-INV-INOBT-001-0,
  XFS-INV-INOBT-015-0, XFS-INV-INOBT-016-0, XFS-INV-INOBT-026-0, XFS-INV-INOBT-045-0, XFS-INV-INOBT-046-0, XFS-INV-INODE-068-0, XFS-INV-INODE-074-0,
  XFS-INV-INODE-128-0, XFS-INV-INV-DIR-014-0, XFS-INV-INV-DIR-021-0, XFS-INV-INV-DIR-025-0, XFS-INV-LOG-014-0, XFS-INV-METADIR-075-0,
  XFS-INV-PPTR-001-0, XFS-INV-PPTR-002-0, XFS-INV-PPTR-003-0, XFS-INV-PPTR-012-0, XFS-INV-PPTR-015-0, XFS-INV-QUOTA-003-0, XFS-INV-QUOTA-009-0,
  XFS-INV-REFLINK-003-0, XFS-INV-RMAP-005-0, XFS-INV-RT-001-0, XFS-INV-RT-029-0, XFS-INV-RT-043-0, XFS-INV-RT-058-0, XFS-INV-SB-029-0,
  XFS-INV-SB-031-0, XFS-INV-SB-078-0, XFS-INV-SB-081-0, XFS-INV-SB-116-0.

## Breaks that another image shows (41)

The same check in the same code, with the same kind of wrong answer.

- XFS-INV-ATTR-034-0: as ATTR-023-0
- XFS-INV-ATTR-036-0: as ATTR-008-0
- XFS-INV-ATTR-047-0: as ATTR-046-0
- XFS-INV-BMAP-037-0: as BMAP-020-0
- XFS-INV-BMAP-046-0: as BMAP-027-0
- XFS-INV-DIR-021-0: as DIR-009-0
- XFS-INV-DIR-024-0: as DIR-003-0
- XFS-INV-DIR-072-0: as DIR-003-0
- XFS-INV-INOBT-003-0: as INOBT-002-0
- XFS-INV-INOBT-031-0: as INOBT-002-0
- XFS-INV-INOBT-043-0: as INOBT-002-0
- XFS-INV-INOBT-044-0: as INOBT-002-0
- XFS-INV-INODE-073-0: as ATTR-014-0
- XFS-INV-INODE-085-0: as BMAP-027-0
- XFS-INV-INODE-092-0: as SYMLINK-010, by the source and not by a try: a hole in the map of a link, which xfs_symlink_remote_read gives to
  xfs_buf_read as an address. Its own base, a link of two extents, was not made
- XFS-INV-INV-DIR-009-0: as INV-DIR-005-0
- XFS-INV-INV-DIR-011-0: as DIR-010-0
- XFS-INV-INV-DIR-013-0: as INV-DIR-012-0
- XFS-INV-INV-DIR-018-0: as DIR-003-0
- XFS-INV-INV-DIR-020-0: as DIR-003-0
- XFS-INV-INV-DIR-027-0: as INV-DIR-012-0
- XFS-INV-INV-DIR-052-0: as DIR-035: a leaf entry that does not lead to its name
- XFS-INV-INV-DIR-056-0: as ATTR-031: a node of a hash tree leads back up, and a reader that goes down without counting the levels goes round for
  ever; ATTR-032 shows a chain of leaves that does. For a folder it needs a tree of three levels, above 100000 names, as a folder block has at least
  4096 bytes. Linux hangs there, seen twice in Phase 1 (linux v7.3, 300000 files; runs shared-2-dir056, ended after 600 s, and shared-4-dir056, after
  60 s): ls does not return and waits in xfs_buf_lock for a buffer it holds. With two levels Linux gives an error (DIR-022)
- XFS-INV-INV-DIR-067-0: as INOBT-017-0
- XFS-INV-LOG-005-0: as LOG-007: Linux takes a bad record among the last eight for a torn write, drops it and what follows, and opens; to refuse is as
  right
- XFS-INV-LOG-008-0: as LOG-007-0
- XFS-INV-LOG-010-0: as LOG-009-0
- XFS-INV-LOG-011-0: as LOG-007-0
- XFS-INV-LOG-069-0: as LOG-034-0
- XFS-INV-LOG-070-0: as LOG-007-0
- XFS-INV-LOG-082-0: as BMAP-032-0
- XFS-INV-LOG-084-0: as BMAP-031-0
- XFS-INV-LOG-093-0: as RMAP-025-0
- XFS-INV-LOG-129-0: as LOG-007-0
- XFS-INV-LOG-139-0: as LOG-105-0
- XFS-INV-LOG-146-0: as LOG-020-0
- XFS-INV-SB-010-0: as SB-008-0
- XFS-INV-SB-108-0: as SB-008-0
- XFS-INV-SYMLINK-003-0: as INODE-106-0
- XFS-INV-ZONED-005-0: as SB-041-0
- XFS-INV-ZONED-029-0: as ZONED-024-0

## Breaks that Linux reads as they are (20)

Linux returns what the changed bytes say and notices nothing, and so does every other reader: nothing tells right from wrong.

- XFS-INV-ACL-003-0, XFS-INV-ACL-004-0, XFS-INV-ACL-005-0, XFS-INV-AG-011-0, XFS-INV-ATTR-009-0, XFS-INV-ATTR-015-0, XFS-INV-ATTR-059-0,
  XFS-INV-ATTR-061-0, XFS-INV-ATTR-064-0, XFS-INV-BMAP-010-0, XFS-INV-BMAP-018-0, XFS-INV-BMAP-050-0, XFS-INV-BMAP-051-0, XFS-INV-DIR-007-0,
  XFS-INV-DIR-028-0, XFS-INV-INODE-036-0, XFS-INV-INODE-060-0, XFS-INV-INODE-099-0, XFS-INV-INV-DIR-024-0, XFS-INV-LOG-032-0.

## Breaks of a type or version (10)

The changed field is a magic, a version or a feature. A reader that ignores it gives the right data, and none can know what else it would mean.

- XFS-INV-INODE-002-0: the magic of an inode: a file of its own cluster fails in Linux, and a reader without the check reads all data right.
- Without a remark: XFS-INV-ATTR-004-0, XFS-INV-INOBT-037-0, XFS-INV-INODE-010-0, XFS-INV-INV-DIR-006-0, XFS-INV-LOG-006-0, XFS-INV-RT-014-0,
  XFS-INV-SB-058-0, XFS-INV-SB-059-0, XFS-INV-SPECIAL-002-0.

## Breaks that change a shown number and nothing else (6)

The only difference is the size of the folder, file or link, which is the number that the break itself wrote.

- XFS-INV-DIR-005-0, XFS-INV-DIR-026-0, XFS-INV-DIR-037-0, XFS-INV-INODE-005-0, XFS-INV-INODE-096-0, XFS-INV-INV-DIR-032-0.

## Held, but no wrong reader proves it

[proof-kinds.tsv](proof-kinds.tsv) has a line for each of the 776 pairs of a case and an image; [siblings.tsv](siblings.tsv) has the image or folder
  where the same reader is right.

- 502 are proven: 480 with other data, 22 by a reader that refuses what Linux reads.
- 174 are of no matter to a reader of files: only a checker or a writer meets the form.
- 93 are judged: the mistake is described, and no reader with it was written.
- 7 are of volumes that Linux 7.3 refuses though the format of their time allowed them, or that must be refused.

## Held, but not as the record makes it

[departures.tsv](departures.tsv) has each image whose options or steps differ from the record, with the reason why the form is the same.

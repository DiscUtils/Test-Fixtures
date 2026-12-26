# xfs-4k-inv-sb-036-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-036: AGI 0, byte 20 (byte 1044 of the image), 4 bytes: `7fffffff`, was `00000003`. The mistake it shows: A reader that uses the inode btree without checking agi_root goes wrong a step later: it reads 4096 bytes at 8796093018112, past the end of the disk (134086656). An empty or partial tree without an error is wrong. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: Every metadata block pointer a structure stores names a disk address (daddr) that is non-negative and below the device's sector count (btp->bt_nr_sectors). The rest of the volume is sound.

The break: AGI 0, byte 20 (byte 1044 of the image), 4 bytes: `7fffffff`, was `00000003`.

Linux 7.3 refuses the volume. The kernel says: `AG 0: Corrupt inobt pointer at level 1 index 0`. `xfs_repair` finds it and repairs it without a loss.

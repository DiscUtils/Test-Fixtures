# xfs-4k-inv-sb-014-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-014: Superblock 0, byte 123 (byte 123 of the image), 1 byte: `02`, was `03`. The mistake it shows: One that checks nothing: /a100 is missing; /a101 is missing (873 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: sb_inodesize is a power of two between XFS_DINODE_MIN_SIZE (256) and XFS_DINODE_MAX_SIZE (2048), sb_inodelog equals its log2, sb_inopblock equals sb_blocksize divided by sb_inodesize rounded up, and sb_inopblog equals sb_blocklog - sb_inodelog. The rest of the volume is sound.

The break: Superblock 0, byte 123 (byte 123 of the image), 1 byte: `02`, was `03`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.

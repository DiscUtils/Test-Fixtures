# xfs-4k-inv-ag-002-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-AG-002: Superblock 0, byte 124 (byte 124 of the image), 1 byte: `0e`, was `0d`. The mistake it shows: takes blocks and inodes of a group for others: files of one folder show the bytes of files in another; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock says that the group number starts at bit 14 of a block number, where it starts at bit 13. The rest of the volume is sound.

The break: Superblock 0, byte 124 (byte 124 of the image), 1 byte: `0e`, was `0d`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.

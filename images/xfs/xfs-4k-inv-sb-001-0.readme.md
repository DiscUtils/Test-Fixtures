# xfs-4k-inv-sb-001-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-001: Superblock 0, byte 56 (byte 56 of the image), 8 bytes: `0000000000000084`, was `0000000000000080`. The mistake it shows: does not check the checksum and shows the tree of the old root: /cases and /company are there although the bytes of the superblock name the inode of /d as the root. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A v5 superblock's sb_crc (offset 224) is the CRC32C of the whole sb_sectsize sector with the 4 crc bytes zeroed. The rest of the volume is sound.

The break: Superblock 0, byte 56 (byte 56 of the image), 8 bytes: `0000000000000084`, was `0000000000000080`.

Linux 7.3 refuses the volume. The kernel says: `Metadata CRC error detected at xfs_sb_read_verify, xfs_sb block 0x0`. `xfs_repair` finds it and repairs it without a loss.

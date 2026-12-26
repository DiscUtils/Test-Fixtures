# xfs-4k-inv-sb-038-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-038: Superblock 0, byte 192 (byte 192 of the image), 1 byte: `05`, was `00`. The mistake it shows: One that checks nothing and takes sizes from the superblock's shifts: /block/a020 is missing; /block/a022 is missing (40 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: sb_dirblklog + sb_blocklog is at most 16 (XFS_MAX_BLOCKSIZE_LOG). The rest of the volume is sound.

The break: Superblock 0, byte 192 (byte 192 of the image), 1 byte: `05`, was `00`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.

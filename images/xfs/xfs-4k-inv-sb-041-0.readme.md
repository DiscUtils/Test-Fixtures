# xfs-4k-inv-sb-041-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes, zoned; an internal log of 16384 blocks, clean; an external realtime section of 524288 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-041: Superblock 0, byte 80 (byte 80 of the image), 4 bytes: `00000002`, was `00000001`. Superblock 0, byte 24 (byte 24 of the image), 8 bytes: `0000000000040000`, was `0000000000080000`. Superblock 0, byte 276 (byte 276 of the image), 4 bytes: `00008000`, was `00010000`. Superblock 0, byte 125 (byte 125 of the image), 1 byte: `12`, was `13`. The mistake it shows: A reader that opens the volume but takes sb_rgextents as the group size in blocks, without multiplying by sb_rextsize: it places realtime groups after group 0 at half their offset and returns other bytes for files there. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A ZONED v5 superblock (XFS_SB_FEAT_INCOMPAT_ZONED) has sb_rextsize 1. The rest of the volume is sound.

The break: Superblock 0, byte 80 (byte 80 of the image), 4 bytes: `00000002`, was `00000001`. Superblock 0, byte 24 (byte 24 of the image), 8 bytes: `0000000000040000`, was `0000000000080000`. Superblock 0, byte 276 (byte 276 of the image), 4 bytes: `00008000`, was `00010000`. Superblock 0, byte 125 (byte 125 of the image), 1 byte: `12`, was `13`.

Linux 7.3 refuses the volume. The kernel says: `realtime geometry check failed`. `xfs_repair` finds it and repairs it without a loss.

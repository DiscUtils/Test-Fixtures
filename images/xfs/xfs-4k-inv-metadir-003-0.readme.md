# xfs-4k-inv-metadir-003-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 65536 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-METADIR-003: Superblock 0, byte 80 (byte 80 of the image), 4 bytes: `00000000`, was `00000001`. The mistake it shows: divides by the zero sb_rextsize and crashes, or uses it for the realtime group size and returns wrong bytes for /company/realtime without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A METADIR superblock's rtgroup geometry is consistent: sb_rextsize non-zero, sb_rgextents between XFS_MIN_RGEXTENTS and XFS_MAX_RGBLOCKS / sb_rextsize, sb_rgcount at most XFS_MAX_RGNUMBER and equal to howmany(sb_rextents, sb_rgextents), the EXCHRANGE incompat bit set, and sb_rgblklog equal to xfs_highbit64(sb_rgextents * sb_rextsize - 1) + 1. The rest of the volume is sound.

The break: Superblock 0, byte 80 (byte 80 of the image), 4 bytes: `00000000`, was `00000001`.

Linux 7.3 refuses the volume. The kernel says: `Realtime extent size must not be zero`. `xfs_repair` finds it and repairs it without a loss.

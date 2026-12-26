# xfs-4k-inv-log-105-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-105: In the last BUF item of the log, region 1, byte 88, 4 bytes (byte 157327536 of the image): `00000003`, was `00000004`. In the last BUF item of the log, region 1, byte 8, 8 bytes (byte 157327456 of the image): `000000000000e100`, was `0000000000012c00`. In the last BUF item of the log, region 1, byte 144, 8 bytes (byte 157327592 of the image): `000000000000a0d3`, was `000000000000ebd3`. The mistake it shows: A reader without this check (log.shrunk) goes wrong a step later: [log.icreate] [log.icreate] new inodes at 3/16: 64 of 512 bytes in 8 blocks (10 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A superblock buffer item for the primary superblock in the log carries sb_agcount and sb_rgcount not below the values of the superblock being recovered. The rest of the volume is sound.

The break: In the last BUF item of the log, region 1, byte 88, 4 bytes (byte 157327536 of the image): `00000003`, was `00000004`. In the last BUF item of the log, region 1, byte 8, 8 bytes (byte 157327456 of the image): `000000000000e100`, was `0000000000012c00`. In the last BUF item of the log, region 1, byte 144, 8 bytes (byte 157327592 of the image): `000000000000a0d3`, was `000000000000ebd3`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Shrinking AG count in log recovery not supported`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

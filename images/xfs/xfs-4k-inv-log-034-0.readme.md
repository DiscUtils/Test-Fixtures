# xfs-4k-inv-log-034-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-034: In the last record of the log, header byte 4, 4 bytes (byte 157346820 of the image): `feedbabe`, was `00000001`. The mistake it shows: Does not compare the cycle and replays the last record too, or replays nothing at all. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: No record header's h_cycle equals XLOG_HEADER_MAGIC_NUM 0xFEEDbabe, which is reserved as an invalid cycle number. The rest of the volume is sound.

The break: In the last record of the log, header byte 4, 4 bytes (byte 157346820 of the image): `feedbabe`, was `00000001`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error head_block >= tail_block || head_cycle != tail_cycle + 1 at line 1644 of file fs/xfs/xfs_log_recover.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

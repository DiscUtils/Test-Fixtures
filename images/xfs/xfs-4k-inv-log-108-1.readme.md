# xfs-4k-inv-log-108-1

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-108: Region 0 of an INODE item of the log was made 60 bytes long (byte 67168816 of the image). The mistake it shows: One that goes on behind the damage, or replays nothing at all. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The first region of an inode log item is sizeof(xfs_inode_log_format) (56 bytes) or the 32-bit form sizeof(xfs_inode_log_format_32) (52 bytes) long. The rest of the volume is sound.

The break: Region 0 of an INODE item of the log was made 60 bytes long (byte 67168816 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `xfs_buf_map_verify: daddr 0x8000000000 out of range, EOFS 0x40000`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

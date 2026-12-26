# xfs-4k-inv-log-108-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-108: In the last INODE item of the log whose logged mode is 0100600 (the inode of /f; other INODE items follow it in the log), region 0, byte 44, 4 bytes (byte 157336504 of the image): `0da71fd5`, was `00000000`. In the same region, byte 48, 8 bytes (byte 157336508 of the image): `0000000069000000`, was `2000000000100000`. In the operation header of that region, byte 4 (oh_len), 4 bytes (byte 157336452 of the image): `0000002c`, was `00000038`. In the header of the log record that holds it, byte 40 (h_num_logops), 4 bytes (byte 157334568 of the image): `0000001a`, was `00000019`. The record's checksum was recomputed. The mistake it shows: One that goes on behind the damage, or replays nothing at all. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The first region of an inode log item is sizeof(xfs_inode_log_format) (56 bytes) or the 32-bit form sizeof(xfs_inode_log_format_32) (52 bytes) long. The rest of the volume is sound.

The break: In the last INODE item of the log, region 0, byte 44, 4 bytes (byte 157336504 of the image): `0da71fd5`, was `00000000`. In the last INODE item of the log, region 0, byte 48, 8 bytes (byte 157336508 of the image): `0000000069000000`, was `2000000000100000`. In the last INODE item of the log, the operation header of region 0, byte 4, 4 bytes (byte 157336452 of the image): `0000002c`, was `00000038`. In the last INODE item of the log, the operation header of region 0, byte 40, 4 bytes (byte 157334568 of the image): `0000001a`, was `00000019`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `xfs_buf_map_verify: daddr 0x8000000000 out of range, EOFS 0x96000`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

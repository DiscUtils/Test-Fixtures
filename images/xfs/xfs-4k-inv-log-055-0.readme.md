# xfs-4k-inv-log-055-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-055: In the last INODE item of the log, region 1, byte 152, 8 bytes (byte 157338384 of the image): `8900000000000000`, was `8800000000000000`. The mistake it shows: One that goes on behind the damage, or replays nothing at all. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The on-disk inode an inode log item is replayed onto carries the inode magic XFS_DINODE_MAGIC (0x494e), and the logged xfs_log_dinode di_ino equals the item's ilf_ino. The rest of the volume is sound.

The break: In the last INODE item of the log, region 1, byte 152, 8 bytes (byte 157338384 of the image): `8900000000000000`, was `8800000000000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error Bad dinode after recovery at line 578 of file fs/xfs/xfs_inode_item_recover.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

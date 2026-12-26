# xfs-4k-inv-log-071-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The volume breaks this rule: In an inode log item, XFS_ILOG_DOWNER (0x200) is set only with XFS_ILOG_DBROOT on a v3 inode whose data fork is a bmbt root, and XFS_ILOG_AOWNER (0x400) only with XFS_ILOG_ABROOT on a v3 inode whose attr fork is a bmbt root. The rest of the volume is sound.

The break: In the last INODE item of the log, region 0, byte 4, 4 bytes (byte 157337656 of the image): `05020000`, was `05000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x88 dinode`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

# xfs-4k-inv-log-111-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-111: In the last INODE item of the log, region 1, byte 24, 8 bytes (byte 157340304 of the image): `0200000000000000`, was `0100000000000000`. The mistake it shows: One that checks nothing returns content for /f, with old bytes at 8 KiB where the hole is. One that ignores the log shows the old state without /f and without the moved names. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The extent counts of a log dinode (nextents + anextents) do not exceed its di_nblocks. The rest of the volume is sound.

The break: In the last INODE item of the log, region 1, byte 24, 8 bytes (byte 157340304 of the image): `0200000000000000`, was `0100000000000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error Bad log dinode extent counts at line 260 of file fs/xfs/xfs_inode_item_recover.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

# xfs-4k-inv-log-022-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-022: In an INODE item of the log, region 1, byte 0, 2 bytes (byte 157329356 of the image): `0000`, was `4e49`. The mistake it shows: writes the bad inode over the one on the disk, and the file is lost. One that skips the damage and goes on shows the names after the whole log (`one-moved`, `two-moved`, `new`, 70 files in `many`). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The inode that the log holds for the first file has no inode magic number. The rest of the volume is sound.

The break: In an INODE item of the log, region 1, byte 0, 2 bytes (byte 157329356 of the image): `0000`, was `4e49`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error ldip->di_magic != XFS_DINODE_MAGIC at line 370 of file fs/xfs/xfs_inode_item_recover.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

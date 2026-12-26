# xfs-4k-inv-bmap-035-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes; an internal log of 16384 blocks, dirty; an external realtime section of 65536 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-BMAP-035: A transaction with one BUI item was added at the end of the log (byte 157460487 of the image). The mistake it shows: [without log.bui-inode] does not make this check and carries out the unmap: /f has other bytes, all zeros. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A bmap-update intent's REALTIME flag (me_flags bit 29) is set exactly when the fork of the inode it names is realtime. The rest of the volume is sound.

The break: A transaction with one BUI item was added at the end of the log (byte 157460487 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `Failed to recover intents`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

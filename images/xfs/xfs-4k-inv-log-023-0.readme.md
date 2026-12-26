# xfs-4k-inv-log-023-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-023: In an INODE item of the log, region 0, byte 4, 4 bytes (byte 157334404 of the image): `c1000000`, was `81000000`. The mistake it shows: Skips the damaged inode item and goes on: later names appear without the attributes `user.k0` to `user.k4` of /same, or with them. One that treats the region as a B+tree root writes a wrong attribute fork. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The inode item of the file `same` in the log says it holds two forms of the attribute fork at once. The rest of the volume is sound.

The break: In an INODE item of the log, region 0, byte 4, 4 bytes (byte 157334404 of the image): `c1000000`, was `81000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `xlog_recover_inode_commit_pass2: Invalid flag`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

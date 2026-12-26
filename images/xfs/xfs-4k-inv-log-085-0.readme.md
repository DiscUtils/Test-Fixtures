# xfs-4k-inv-log-085-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-085: A transaction with one BUI item was added at the end of the log (byte 157464583 of the image). A transaction with one BUD item was added at the end of the log (byte 157465607 of the image). Region 0 of a BUD item of the log was made 8 bytes long (byte 157466159 of the image). The mistake it shows: Reads on and shows /f with its old bytes, although the transaction before the damaged item takes its extent away. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A BUD (bmap done item) region is exactly sizeof(struct xfs_bud_log_format) = 16 bytes. The rest of the volume is sound.

The break: A transaction with one BUI item was added at the end of the log (byte 157464583 of the image). A transaction with one BUD item was added at the end of the log (byte 157465607 of the image). Region 0 of a BUD item of the log was made 8 bytes long (byte 157466159 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_bud_commit_pass2 at line 708 of file fs/xfs/xfs_bmap_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

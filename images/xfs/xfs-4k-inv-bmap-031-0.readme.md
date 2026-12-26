# xfs-4k-inv-bmap-031-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-BMAP-031: A transaction with one BUI item was added at the end of the log (byte 157464583 of the image). The mistake it shows: does not check the count of the BUI item (2, but the item is 48 bytes and holds one extent): it applies the item, so /f loses its extent and reads as 6 zero bytes, or it reads a second extent from behind the end of the item. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A bmap-update intent (BUI) log item carries exactly one extent (bui_nextents 1) and its format record has the length for that count. The rest of the volume is sound.

The break: A transaction with one BUI item was added at the end of the log (byte 157464583 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_bui_commit_pass2 at line 664 of file fs/xfs/xfs_bmap_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

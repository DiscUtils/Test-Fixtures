# xfs-4k-inv-bmap-032-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-BMAP-032: A transaction with one BUI item was added at the end of the log (byte 157464583 of the image). The mistake it shows: [without log.bui-extent] does not make this check: it carries out the unmap despite the undefined flag bit 28, so /f reads as all zeros. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A BUI extent carries only defined me_flags bits and a type code of MAP (1) or UNMAP (2). The rest of the volume is sound.

The break: A transaction with one BUI item was added at the end of the log (byte 157464583 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xfs_bmap_recover_work at line 509 of file fs/xfs/xfs_bmap_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

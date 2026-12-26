# xfs-4k-inv-log-026-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-026: A transaction with one EFI item was added at the end of the log (byte 157464583 of the image). Before that, xfs_db: `path /f`, `write core.size 0`, `write core.nblocks 0`, `write core.nextents 0`. In the first EFI item of the log, region 0, byte 4, 4 bytes (byte 157465144 of the image): `02000000`, was `01000000`. The mistake it shows: Nothing differs in the files: a reader that reports the free space frees whatever follows as a second extent; right is a refusal at the replay. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The log asks to free two extents and lists one. The rest of the volume is sound.

The break: A transaction with one EFI item was added at the end of the log (byte 157464583 of the image). Before that, xfs_db: `path /f`, `write core.size 0`, `write core.nblocks 0`, `write core.nextents 0`. In the first EFI item of the log, region 0, byte 4, 4 bytes (byte 157465144 of the image): `02000000`, was `01000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `XFS: Internal error xfs_efi_copy_format at line 232 of file fs/xfs/xfs_extfree_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

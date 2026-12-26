# xfs-4k-inv-log-086-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-086: A transaction with one EFI item was added at the end of the log (byte 157464583 of the image). Before that, xfs_db: `path /f`, `write core.size 0`, `write core.nblocks 0`, `write core.nextents 0`. Region 0 of an EFI item of the log was made 8 bytes long (byte 157465135 of the image). The mistake it shows: One that does not check the region's length reads the EFI's id and extents past the 8 bytes of the region, and frees blocks by those wrong values or fails without a clear error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: An EFI log item region (XFS_LI_EFI and XFS_LI_EFI_RT) is at least xfs_efi_log_format_sizeof(0) = 16 bytes. The rest of the volume is sound.

The break: A transaction with one EFI item was added at the end of the log (byte 157464583 of the image). Before that, xfs_db: `path /f`, `write core.size 0`, `write core.nblocks 0`, `write core.nextents 0`. Region 0 of an EFI item of the log was made 8 bytes long (byte 157465135 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_efi_commit_pass2 at line 872 of file fs/xfs/xfs_extfree_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

# xfs-4k-inv-rmap-025-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-RMAP-025: A transaction with one RUI item was added at the end of the log (byte 268611079 of the image). In the first RUI item of the log, region 0, byte 4, 4 bytes (byte 268611640 of the image): `02000000`, was `01000000`. The mistake it shows: makes none of the checks of this structure (log): it reads behind the end of the block or item: a rui item of 48 bytes (274 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The data region of an RUI log item is exactly sizeof(struct xfs_rui_log_format) + rui_nextents * sizeof(struct xfs_map_extent) bytes (16 + 32 * rui_nextents), and at least 16 bytes. The rest of the volume is sound.

The break: A transaction with one RUI item was added at the end of the log (byte 268611079 of the image). In the first RUI item of the log, region 0, byte 4, 4 bytes (byte 268611640 of the image): `02000000`, was `01000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_rui_commit_pass2 at line 761 of file fs/xfs/xfs_rmap_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

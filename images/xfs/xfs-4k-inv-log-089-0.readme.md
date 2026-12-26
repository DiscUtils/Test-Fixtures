# xfs-4k-inv-log-089-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-089: A transaction with one CUI item was added at the end of the log (byte 157464583 of the image). In the first CUI item of the log, region 0, byte 4, 4 bytes (byte 157465144 of the image): `02000000`, was `01000000`. The mistake it shows: replays the log without comparing the length of the CUI region (32 bytes) with cui_nextents (2, needs 48): it reads a second extent behind the end of the region and acts on it, or it fails with a crash instead of a clean refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A CUI (and CUI_RT) log item region is at least xfs_cui_log_format_sizeof(0) = 16 bytes and exactly xfs_cui_log_format_sizeof(cui_nextents) = 16 + 16 * cui_nextents bytes. The rest of the volume is sound.

The break: A transaction with one CUI item was added at the end of the log (byte 157464583 of the image). In the first CUI item of the log, region 0, byte 4, 4 bytes (byte 157465144 of the image): `02000000`, was `01000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_cui_commit_pass2 at line 732 of file fs/xfs/xfs_refcount_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

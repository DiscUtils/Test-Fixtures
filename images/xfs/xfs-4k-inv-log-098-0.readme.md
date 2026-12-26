# xfs-4k-inv-log-098-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-098: A transaction with one XMI item was added at the end of the log (byte 157467655 of the image). Region 0 of an XMI item of the log was made 96 bytes long (byte 157468207 of the image). The mistake it shows: [without log.xmi] does not make this check: /f has other bytes; /g has other bytes; right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The first region of a logged XMI is exactly sizeof(xfs_xmi_log_format) = 88 bytes. The rest of the volume is sound.

The break: A transaction with one XMI item was added at the end of the log (byte 157467655 of the image). Region 0 of an XMI item of the log was made 96 bytes long (byte 157468207 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_xmi_commit_pass2 at line 576 of file fs/xfs/xfs_exchmaps_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

# xfs-4k-inv-log-077-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-077: A transaction with one ATTRI item and one with its ATTRD item were added at the end of the log. In the ATTRI item the length of region 0 (byte 157462572 of the image) is `0000001c`, was `00000028`; the 12 bytes left over (byte 157462608) are an operation header of no known transaction, `ffffffff0000000069000000`; the record counts one operation more (byte 157462056). The superblock's features_log_incompat is 1. The mistake it shows: Wrong is a reader that opens the volume and carries out the intent (an attribute user.filename appears on /filename), or that fails or changes single paths. The ATTRI region is too short (28 bytes, not 40) and its ATTRD follows, so. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: An ATTRI log item's first region (the xfs_attri_log_format) is exactly sizeof(xfs_attri_log_format) = 40 bytes long. The rest of the volume is sound.

The break: A transaction with one ATTRI item was added at the end of the log (byte 157462023 of the image). A transaction with one ATTRD item was added at the end of the log (byte 157463047 of the image). Before that, xfs_db: `sb 0`, `write features_log_incompat 1`. In the first ATTRI item of the log, region 0, byte 28, 12 bytes (byte 157462608 of the image): `ffffffff0000000069000000`, was `080000000c00000000000000`. In the first ATTRI item of the log, the operation header of region 0, byte 40, 4 bytes (byte 157462056 of the image): `00000007`, was `00000006`. In the first ATTRI item of the log, the operation header of region 0, byte 4, 4 bytes (byte 157462572 of the image): `0000001c`, was `00000028`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_attri_commit_pass2 at line 1021 of file fs/xfs/xfs_attr_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

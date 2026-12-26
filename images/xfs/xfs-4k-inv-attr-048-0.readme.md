# xfs-4k-inv-attr-048-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-ATTR-048: Superblock 0, byte 220 (byte 220 of the image), 4 bytes: `00000001`, was `00000000`. A transaction with one ATTRI item was added at the end of the log (byte 157462023 of the image). A transaction with one ATTRD item was added at the end of the log (byte 157463047 of the image). Region 0 of an ATTRD item of the log was made 8 bytes long (byte 157463599 of the image). The mistake it shows: Reads on and shows /f without the attribute user.abcd, or with another value: the transaction before the damaged item sets it to the 8 bytes 12345678. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: An ATTRD (done) log item is exactly sizeof(xfs_attrd_log_format) = 16 bytes (alfd_type 0-1, alfd_size 2-3, __pad 4-7, alfd_alf_id 8-15) and its __pad is zero. The rest of the volume is sound.

The break: Superblock 0, byte 220 (byte 220 of the image), 4 bytes: `00000001`, was `00000000`. A transaction with one ATTRI item was added at the end of the log (byte 157462023 of the image). A transaction with one ATTRD item was added at the end of the log (byte 157463047 of the image). Region 0 of an ATTRD item of the log was made 8 bytes long (byte 157463599 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_attrd_commit_pass2 at line 1171 of file fs/xfs/xfs_attr_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

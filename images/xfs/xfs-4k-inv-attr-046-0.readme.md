# xfs-4k-inv-attr-046-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-ATTR-046: Superblock 0, byte 220 (byte 220 of the image), 4 bytes: `00000001`, was `00000000`. A transaction with one ATTRI item was added at the end of the log (byte 157462023 of the image). In the first ATTRI item of the log, region 0, byte 24, 4 bytes (byte 157462604 of the image): `01010000`, was `01000000`. The mistake it shows: [without log.attri] does not make this check: it replays the ATTRI although alfi_op_flags has a bit above the type byte, and /f gets an attribute user.abcd. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A logged ATTRI format (xfs_attri_log_format) passes xfs_attri_validate: alfi_op_flags has only the type byte (1 SET, 2 REMOVE, 3 REPLACE, 4-6 PPTR_*), alfi_attr_filter only ROOT, SECURE, PARENT or INCOMPLETE bits with at most one namespace bit, PPTR ops only with the parent-pointer feature, the PARENT filter bit and a 12-byte value, plain ops only with LOG_XATTRS, namelen 1..255, SET and REPLACE with value length at most 65536 (XATTR_SIZE_MAX), REMOVE with value length 0, and alfi_ino a valid inode number. The rest of the volume is sound.

The break: Superblock 0, byte 220 (byte 220 of the image), 4 bytes: `00000001`, was `00000000`. A transaction with one ATTRI item was added at the end of the log (byte 157462023 of the image). In the first ATTRI item of the log, region 0, byte 24, 4 bytes (byte 157462604 of the image): `01010000`, was `01000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xlog_recover_attri_commit_pass2 at line 1028 of file fs/xfs/xfs_attr_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

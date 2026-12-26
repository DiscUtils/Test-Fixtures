# xfs-4k-inv-log-147-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-147: In the last INODE item of the log, the operation header of region 2, byte 4, 4 bytes (byte 157336792 of the image): `e5be9e46`, was `0000000c`. In the last INODE item of the log, the operation header of region 2, byte 8, 4 bytes (byte 157336796 of the image): `00000008`, was `69000000`. In the last INODE item of the log, region 2, byte 0, 4 bytes (byte 157336800 of the image): `69000000`, was `73686f72`. In the last INODE item of the log, the operation header of region 1, byte 4, 4 bytes (byte 157336604 of the image): `000000b4`, was `000000b0`. The mistake it shows: One that checks nothing: /l has the target "b't-target\\x00\\x00\\x00\\x00'" for "b'short-target'"; right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The logged dinode region of an inode log item is no longer than the xfs_log_dinode size of the filesystem's inode version (xfs_log_dinode_size: the whole struct with v3 inodes, up to di_next_unlinked with v2). The rest of the volume is sound.

The break: In the last INODE item of the log, the operation header of region 2, byte 4, 4 bytes (byte 157336792 of the image): `e5be9e46`, was `0000000c`. In the last INODE item of the log, the operation header of region 2, byte 8, 4 bytes (byte 157336796 of the image): `00000008`, was `69000000`. In the last INODE item of the log, region 2, byte 0, 4 bytes (byte 157336800 of the image): `69000000`, was `73686f72`. In the last INODE item of the log, the operation header of region 1, byte 4, 4 bytes (byte 157336604 of the image): `000000b4`, was `000000b0`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error Bad log dinode size at line 476 of file fs/xfs/xfs_inode_item_recover.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

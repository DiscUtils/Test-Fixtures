# xfs-4k-inv-log-097-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-097: Superblock 0, byte 216 (byte 216 of the image), 4 bytes: `000000ab`, was `000000eb`. A transaction with one XMI item was added at the end of the log (byte 157467655 of the image). A transaction with one XMD item was added at the end of the log (byte 157468679 of the image). In the first XMD item of the log, region 0, byte 8, 8 bytes (byte 157469244 of the image): `0200000000000000`, was `0100000000000000`. The mistake it shows: [without log.xmi-extent] does not make this check: it carries out the exchange, so /f and /g have each other's first block. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: An XMI (XFS_LI_XMI) occurs in a log only on a v5 filesystem with the exchange-range feature (sb_features_incompat XFS_SB_FEAT_INCOMPAT_EXCHRANGE, 1<<6). The rest of the volume is sound.

The break: Superblock 0, byte 216 (byte 216 of the image), 4 bytes: `000000ab`, was `000000eb`. A transaction with one XMI item was added at the end of the log (byte 157467655 of the image). A transaction with one XMD item was added at the end of the log (byte 157468679 of the image). In the first XMD item of the log, region 0, byte 8, 8 bytes (byte 157469244 of the image): `0200000000000000`, was `0100000000000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xfs_exchmaps_recover_work at line 451 of file fs/xfs/xfs_exchmaps_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

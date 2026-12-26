# xfs-4k-inv-log-065-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-065: A transaction with one XMI item was added at the end of the log (byte 157467655 of the image). A transaction with one XMD item was added at the end of the log (byte 157468679 of the image). In the first XMI item of the log, region 0, byte 36, 4 bytes (byte 157468248 of the image): `07cd232c`, was `06cd232c`. In the first XMD item of the log, region 0, byte 8, 8 bytes (byte 157469244 of the image): `0200000000000000`, was `0100000000000000`. The mistake it shows: [without log.xmi-inode] does not make this check: /f has other bytes; /g has other bytes; right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: An XMI item's xmi_igen1 and xmi_igen2 equal the generation numbers of the inodes xmi_inode1 and xmi_inode2. The rest of the volume is sound.

The break: A transaction with one XMI item was added at the end of the log (byte 157467655 of the image). A transaction with one XMD item was added at the end of the log (byte 157468679 of the image). In the first XMI item of the log, region 0, byte 36, 4 bytes (byte 157468248 of the image): `07cd232c`, was `06cd232c`. In the first XMD item of the log, region 0, byte 8, 8 bytes (byte 157469244 of the image): `0200000000000000`, was `0100000000000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error xfs_xmi_item_recover_intent at line 395 of file fs/xfs/xfs_exchmaps_item.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

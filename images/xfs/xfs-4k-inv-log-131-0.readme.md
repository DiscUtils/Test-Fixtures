# xfs-4k-inv-log-131-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-131: In the first record of the log, data byte 16, 4 bytes (byte 157330448 of the image): `00000011`, was `00000010`. The mistake it shows: [without log.ops] does not make this check: /company/one-moved has another ctime; right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The first op of a transaction holds exactly the xfs_trans_header: oh_len is at most 16 and the first four bytes are th_magic TRAN (0x5452414e). The rest of the volume is sound.

The break: In the first record of the log, data byte 16, 4 bytes (byte 157330448 of the image): `00000011`, was `00000010`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `xlog_recover_add_to_trans: bad header length`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

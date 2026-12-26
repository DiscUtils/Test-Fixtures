# xfs-4k-inv-log-035-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-035: In the first record of the log, data byte 49, 1 byte (byte 157330481 of the image): `02`, was `00`. The mistake it shows: [without log.item-regions] does not make this check: /company/one-moved has another ctime; right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: Every logged item of a committed transaction has at least one region. The rest of the volume is sound.

The break: In the first record of the log, data byte 49, 1 byte (byte 157330481 of the image): `02`, was `00`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `xlog_recover_reorder_trans: committed log item has no regions`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

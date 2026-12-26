# xfs-4k-inv-log-130-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, no-record.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-130: The 512 bytes of block 0 of the log are zero (byte 157315072 of the image). The mistake it shows: One that takes the log as empty and opens the volume without a word shows the tree from before the replay: /cases/XFS-INV-LOG-130 has the size '6' for '15'; /cases/XFS-INV-LOG-130/f is missing; /company/one and /company/two are still there. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A log that holds records keeps a non-zero cycle number in its first basic block: a log whose block 0 holds cycle 0 is read as totally zeroed, so the committed transactions after the tail are not replayed. The rest of the volume is sound.

The break: The 512 bytes of block 0 of the log are zero (byte 157315072 of the image).

Linux 7.3 refuses every mount that reads the log. The kernel says: `totally zeroed log`. `xfs_repair` finds it and repairs it without a loss.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

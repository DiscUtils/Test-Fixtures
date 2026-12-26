# xfs-4k-inv-log-012-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-012: In the last record of the log, header byte 24, 8 bytes (byte 157346840 of the image): `0000000100000064`, was `000000010000001d`. The mistake it shows: [without log.record] does not make this check: /company/one appears, which the volume does not have; /company/two appears, which the volume does not have (29 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: In a dirty log the tail block named by BLOCK_LSN of h_tail_lsn of the last record lies inside the log (below the log size in basic blocks) and precedes the head in ring order, so the record chain from tail to head can be read. The rest of the volume is sound.

The break: In the last record of the log, header byte 24, 8 bytes (byte 157346840 of the image): `0000000100000064`, was `000000010000001d`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error hlen <= 0 || hlen > bufsize at line 2993 of file fs/xfs/xfs_log_recover.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

# xfs-4k-inv-log-128-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-128: In the tail record of the dirty log (log block 37, the first record that replay reads), h_size, header byte 320, 4 bytes (byte 157334336 of the image): `00000000`, was `00010000`. The record's h_crc is recomputed. The mistake it shows: makes none of the checks of this structure (log): it takes one header block instead of two and replays the record or a part of it, or skips the record and replays the later ones. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: On a log version 2 record whose h_len exceeds one block, h_size is the log buffer size that fixes the number of header blocks and is at least h_len. The rest of the volume is sound.

The break: In the first record of the log, header byte 320, 4 bytes (byte 157334336 of the image): `00000000`, was `00010000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error hlen <= 0 || hlen > bufsize at line 2993 of file fs/xfs/xfs_log_recover.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

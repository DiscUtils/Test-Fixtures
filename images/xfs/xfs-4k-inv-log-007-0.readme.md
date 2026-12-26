# xfs-4k-inv-log-007-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The volume breaks this rule: A record header's h_len is above 0 and at most the record buffer size (h_size, itself at most XLOG_MAX_RECORD_BSIZE 262144). The rest of the volume is sound.

The break: In the last record of the log, header byte 12, 4 bytes (byte 157346828 of the image): `00100000`, was `00000400`.

Linux 7.3 mounts and reports nothing.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.

# xfs-4k-log-old-mkfs

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume with a 64 KiB log stripe unit whose last record is the unmount record as old mkfs.xfs wrote it: longer than the record size in its header, with one header block and no checksum. A reader that rejects a record longer than that size, or expects a second header block, refuses a volume the driver mounts.

No driver ever mounted the volume: `mkfs.xfs` filled it from a folder. The record is the only one in the log, so a reader that refuses it has no log to fall back on.

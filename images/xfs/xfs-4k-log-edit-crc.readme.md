# xfs-4k-log-edit-crc

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume was unmounted, so its log holds nothing to replay. Its last record, the one that says so, has a wrong checksum. Linux looks at the checksum only when it replays, and mounts the volume without a message.

A reader that checks every record first refuses a volume that is sound.

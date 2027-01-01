# xfs-val-4k-log-append-rt

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty; an external realtime section of 16384 blocks.

Log items for realtime files on a volume with realtime groups. Some intents have their done item and must not be carried out again. A change of an extent map and an exchange between two files are open, and the replay finishes them.

A change of mode stands behind the first realtime items, so a reader that stops at them shows the old mode.

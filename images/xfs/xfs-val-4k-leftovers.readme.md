# xfs-val-4k-leftovers

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume whose files keep old bytes beside what is in use: extent records behind the last counted one, the end of a longer link target, and a removed attribute behind the last one of the list. A reader that goes by zero bytes instead of the counts shows them. The same volume has a file with a block at 16 TiB and two names that differ only in case.

# xfs-val-xattr-025

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 2048-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A file with 255 attributes in its inode, the most that the count of one byte holds. A reader that takes this byte as signed sees a negative count and shows no attribute.

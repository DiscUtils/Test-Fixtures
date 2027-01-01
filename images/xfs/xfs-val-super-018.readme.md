# xfs-val-super-018

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A version 5 volume without a metadata directory. The realtime bitmap and summary inodes and the three quota inodes are named by fields of the superblock.

A reader that looks for these inodes under a metadata directory on every version 5 volume finds nothing here.

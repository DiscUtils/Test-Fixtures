# xfs-4k-edit-grow-cut

**Facts** (generated from the build log and the tally): a 375 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 5 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume was cut off while it was being grown: the first superblock has five groups, the four copies still say four. The file lies in the fifth group.

The first superblock is right. A reader that trusts the copies loses the file.

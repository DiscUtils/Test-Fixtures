# xfs-4k-inode2k

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 2048-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The largest inode a 4096-byte block allows: two to a block, half of a block being the limit. A reader that assumes 512 bytes, or that computes an inode's place from the inode number with a fixed shift, finds the wrong inode. Nothing else differs from the base volume.

# xfs-4k-full-ag

**Facts** (generated from the build log and the tally): a 375 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 5 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Every inode of every group of inodes is in use, so the trees of free inodes are empty. One allocation group was added by growing the volume and never used, so its list of spare blocks is empty too.

A tool that reads these structures must accept empty ones.

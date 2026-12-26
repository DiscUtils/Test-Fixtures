# xfs-4k-rtgroups-many

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 81920 blocks.

Twenty groups, so the metadata directory that lists each group's files no longer fits in its inode and takes one directory block. File contents do not depend on it; a reader that loads the group files from that directory must handle the block form.

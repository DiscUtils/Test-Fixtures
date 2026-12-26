# xfs-4k-edit-orphans-lost

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Files that lost their last name but keep their inode are on the lists of such files: one alone, and a chain of two beside a third.

Each folder has one file, `kept`. A reader that lists the inodes in use, or follows the lists, shows files that are not there.

# xfs-4k-odd-ag

**Facts** (generated from the build log and the tally): a 301 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The group size is no power of two, so inode numbers have gaps between groups. Folders with a file each lie in several groups. A reader that multiplies group number by group size looks in the wrong place.

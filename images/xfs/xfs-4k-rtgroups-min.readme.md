# xfs-4k-rtgroups-min

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 16 blocks.

Groups of two extents, the smallest allowed, eight of them on a realtime device of 16 blocks. One file covers most of them in several extents. The first extent of group 0 holds the realtime superblock.

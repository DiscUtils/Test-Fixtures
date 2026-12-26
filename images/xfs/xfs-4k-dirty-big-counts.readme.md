# xfs-4k-dirty-big-counts

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

With the feature nrext64 an inode keeps its extent counts in wider fields: 64 bits at byte 24 for the data, 32 bits at byte 76 for the attributes. In the log the places of the older counts then hold 0 for this file. `/cases/XFS-LOG-178/subject` has two extents with a hole between them, and everything about it is in the log only. A replay that looks at the older places finds no extent, so the file has its size of 12288 bytes and reads as zeros. `xfs-4k-dirty-small-fields` is the same sort of volume with the older counts.

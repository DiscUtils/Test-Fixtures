# xfs-4k-rt-edit

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 16384 blocks.

A realtime extent has 16 blocks here. A folder was edited to pass on an extent size of one block, and the superblock counts one free realtime extent too few.

The files read as usual; `xfs_repair` sets both right.

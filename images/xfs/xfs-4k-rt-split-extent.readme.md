# xfs-4k-rt-split-extent

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 16384 blocks.

A realtime file that was cut down inside its last realtime extent of 64 KiB. A written and an unwritten record share this extent, and the unwritten one lies behind the end of the file.

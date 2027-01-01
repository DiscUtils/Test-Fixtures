# xfs-val-realtime-007

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, spinodes; an internal log of 16384 blocks, dirty; an external realtime section of 16384 blocks.

A crash right after writing realtime files on a volume without realtime groups: the log holds the bitmap and summary buffers, which have no header, and nothing is written back. A reader that does not replay sees no files.

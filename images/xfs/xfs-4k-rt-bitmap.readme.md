# xfs-4k-rt-bitmap

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 160003 blocks.

The free space bitmap of this realtime device takes five blocks. The first block's worth of space is all in use, a free run goes on from one bitmap block into the next, and the last word is only partly used, because the number of extents is not a multiple of 32.

A reader that stops at a word's or a block's end cuts such a run in two; one that counts the unused bits of the last word finds space that does not exist.

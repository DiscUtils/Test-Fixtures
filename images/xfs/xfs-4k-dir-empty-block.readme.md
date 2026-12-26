# xfs-4k-dir-empty-block

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A folder with an empty block among its data blocks. A removal leaves such a block when no space is free to give the block back. The names behind it still count, so a reader must not stop there.

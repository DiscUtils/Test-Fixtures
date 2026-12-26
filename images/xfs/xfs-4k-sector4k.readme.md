# xfs-4k-sector4k

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 4096-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Data and log sectors are 4096 bytes. The allocation group headers and the free list sit one large sector apart, and the log records are padded to that size. A reader that assumes 512-byte sectors looks for the headers in the wrong places and checks the superblock checksum over too few bytes. Each topic folder holds one small plain file.

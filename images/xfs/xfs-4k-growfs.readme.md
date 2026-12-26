# xfs-4k-growfs

**Facts** (generated from the build log and the tally): a 400 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 6 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The filesystem was grown and then written. The secondary superblocks carry older counters than the primary. No file differs; only a tool that trusts a secondary would be misled.

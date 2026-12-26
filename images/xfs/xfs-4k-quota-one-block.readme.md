# xfs-4k-quota-one-block

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

User quota with a quota file of one block, holding the records of low user numbers only.

Users 5 and 29 have limits and files. A user outside the block has no record, which is no damage.

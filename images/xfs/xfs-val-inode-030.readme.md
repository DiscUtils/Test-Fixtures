# xfs-val-inode-030

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The extent record of a folder of one block has the mark "never written" (bit 63 of its first word).

A reader that takes the block of the folder for unwritten returns zeros, so the folder looks empty.

Linux mounts without a word and lists the 16 names; xfs_repair finds the mark and would throw the folder away.

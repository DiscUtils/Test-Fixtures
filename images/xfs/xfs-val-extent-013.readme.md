# xfs-val-extent-013

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, spinodes; an internal log of 16384 blocks, clean.

Three forms that no program writes today, each made by an edit of one field on a volume without reverse map and parent pointers. They are a device number with bits that Linux drops, two attributes of one name of which one is unfinished, and an extent whose end passes block 2^54. The last one lies in a file that Linux lists and does not read.

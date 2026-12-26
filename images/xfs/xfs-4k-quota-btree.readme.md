# xfs-4k-quota-btree

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

User and group quota on, no metadata directory. Thousands of user ids, spaced so that each needs its own dquot block with a hole between, make the user quota file's block map a tree of three levels; a few dozen group ids make the group file a tree of two levels. Each dquot has its own soft block limit, so a reader that looks in the wrong block returns a wrong number. The dquots were made by setting limits, not by giving files to the ids.

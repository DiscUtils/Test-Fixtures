# xfs-4k-long-extent

**Facts** (generated from the build log and the tally): a 20 GiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 2 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Two files whose first extent has the largest length. The first was preallocated, an edit then declared it as written, and Linux wrote data at both ends and in the middle; a reader must follow the whole extent to find it. The second is preallocated and a block longer, stored as two records, and reads as zeros.

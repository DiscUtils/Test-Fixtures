# xfs-4k-edit-quota-edge

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

User and group quota records at the highest numbers: 4294967294 and, by a field edit, 4294967295, whose records lie in the last block a quota file can have.

No user can have the number 4294967295: a field was edited to get it, and Linux shows such an owner as 65534.

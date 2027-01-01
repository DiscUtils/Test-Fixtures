# xfs-val-4k-edit-attr-fixed

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Attribute forms that the Linux driver reads and `xfs_repair` removes: an ACL without entries, an ACL with permission bits beyond read, write and execute, another with padding that is not zero, and an attribute leaf block without an entry.

A reader should read past each of them as the driver does. The volume has no parent pointers, so each list holds only what its case put there.

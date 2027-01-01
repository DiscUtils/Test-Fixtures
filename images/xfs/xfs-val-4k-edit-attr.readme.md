# xfs-val-4k-edit-attr

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Attribute lists and one ACL in forms that are rare or that no writer of today leaves, and that `xfs_repair` passes. An ACL is stored out of the usual order. A short attribute list is empty, has a padding byte that is not zero, or lies in an attribute area at either edge of the inode's space. A new file already has an attribute area with nothing in it. A value is marked unfinished, another has length zero while its block stays mapped, and a tree node has a single child.

A reader that takes for granted sorted ACL entries, at least one attribute in a list, or a value behind every mapped block gets these wrong. The volume has no parent pointers, so each list holds only what its case put there.

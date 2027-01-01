# xfs-val-dir-054

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The type byte in a folder is a hint: 0 says that the writer did not know the type, and the inode has the answer. Three names on this volume have it, so that a reader is tried both in a folder held in the inode and in a folder block, and on a file, a folder and a symbolic link.

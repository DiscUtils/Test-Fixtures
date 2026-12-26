# xfs-4k-inv-bmap-005-1

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The list of a file's pieces is a tree, and its top says that it is the lowest level, although it points to further blocks. A reader that trusts it takes the pointers for pieces of the file. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-BMAP-005/f`), byte 176 (byte 67760 of the image), 2 bytes: `0000`, was `0001`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-BMAP-005/f` fails (EUCLEAN). The kernel says: `corrupt inode 132 (btree)`. `xfs_repair` finds it, and its repair throws data away.

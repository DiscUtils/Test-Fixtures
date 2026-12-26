# xfs-4k-inv-attr-010-1

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The list of the root folder's attributes says that it is 4096 bytes long, while its inode has 40 bytes for it. The count of attributes is right. The rest of the volume is sound.

The break: Inode 128, byte 472 (byte 66008 of the image), 2 bytes: `1000`, was `001f`.

Linux 7.3 refuses the volume. The kernel says: `corrupt inode 128 (bad size 4096 for local fork, size = 40)`. `xfs_repair` finds it, and its repair throws data away.

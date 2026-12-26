# xfs-4k-inv-inode-072-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The inode of a file in an extent tree counts 39 extents, and the tree has 40. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-072/b1`), byte 76 (byte 67660 of the image), 4 bytes: `00000027`, was `00000028`.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-INODE-072/b1` fails (EUCLEAN). The kernel says: `corrupt dinode 132, (btree extents)`. `xfs_repair` finds it and corrects the count: the file is whole afterwards.

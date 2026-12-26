# xfs-4k-inv-symlink-004-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

A link has a target of 1025 bytes, two more than the longest that is allowed. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-SYMLINK-004/link`), byte 56 (byte 67640 of the image), 8 bytes: `0000000000000401`, was `00000000000003ff`. The hash or attribute block at filesystem block 15, byte 1079 (byte 62519 of the image), 2 bytes: `5a5a`, was `0000`.

Linux 7.3 mounts, and an access fails: `readlink` of `/cases/XFS-INV-SYMLINK-004/link` fails (EUCLEAN). The kernel says: `xfs_readlink: inode (132) bad symlink length (1025)`. `xfs_repair` finds it, and its repair throws data away.

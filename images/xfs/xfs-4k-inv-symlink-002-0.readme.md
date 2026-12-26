# xfs-4k-inv-symlink-002-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: A symlink whose data fork is in local format has di_size no larger than the data fork's size (the literal area less any attribute fork). The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-SYMLINK-002/link`), byte 56 (byte 67640 of the image), 8 bytes: `0000000000000151`, was `0000000000000150`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-SYMLINK-002/link` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify_fork, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

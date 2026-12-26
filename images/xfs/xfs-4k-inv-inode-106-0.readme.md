# xfs-4k-inv-inode-106-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: A symlink whose di_size fits in its data fork has di_format LOCAL or EXTENTS. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-106/link`), byte 5 (byte 67589 of the image), 1 byte: `03`, was `01`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-106/link` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify_fork, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

# xfs-4k-inv-bmap-009-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: The attribute fork format di_aformat is local, extents or btree when di_forkoff is nonzero, and di_forkoff * 8 lies inside the literal area. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-BMAP-009/f`), byte 83 (byte 67667 of the image), 1 byte: `04`, was `02`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-BMAP-009/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify_fork, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

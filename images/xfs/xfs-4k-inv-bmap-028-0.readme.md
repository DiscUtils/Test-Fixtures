# xfs-4k-inv-bmap-028-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A fork that the reader maps has its extents present: its format is extents or btree. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-BMAP-028/f`), byte 5 (byte 67589 of the image), 1 byte: `01`, was `02`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-BMAP-028/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify_fork, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

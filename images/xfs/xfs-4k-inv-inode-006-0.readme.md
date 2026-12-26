# xfs-4k-inv-inode-006-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: di_size of an inode is a non-negative 64-bit value: bit 63 is clear. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-006/f`), byte 56 (byte 67640 of the image), 8 bytes: `8000000000000000`, was `0000000000000006`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-006/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

# xfs-4k-inv-inode-004-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: The file type bits of di_mode (mask 0170000) are zero only in a free inode (di_mode 0) and otherwise one of S_IFIFO, S_IFCHR, S_IFDIR, S_IFBLK, S_IFREG, S_IFLNK, S_IFSOCK. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-004/f`), byte 2 (byte 67586 of the image), 2 bytes: `31a4`, was `81a4`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-004/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

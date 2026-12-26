# xfs-4k-inv-inode-015-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: XFS_DIFLAG2_BIGTIME is set in di_flags2 of a v3 inode only on a filesystem with the BIGTIME incompat feature. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-015/file`), byte 120 (byte 67704 of the image), 8 bytes: `0000000000000008`, was `0000000000000000`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-015/file` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

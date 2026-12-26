# xfs-4k-inv-inode-018-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: XFS_DIFLAG_REALTIME is set in di_flags of an in-use inode only when the filesystem has a realtime device. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-018/file`), byte 90 (byte 67674 of the image), 2 bytes: `0001`, was `0000`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-018/file` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it and repairs it without a loss.

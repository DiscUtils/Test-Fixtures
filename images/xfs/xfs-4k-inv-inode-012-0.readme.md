# xfs-4k-inv-inode-012-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: The NREXT64 bit of di_flags2 is set only on a filesystem with the NREXT64 incompat feature, and an inode with it set has di_nrext64_pad (80:2) zero. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-012/x1`), byte 120 (byte 67704 of the image), 8 bytes: `0000000000000018`, was `0000000000000008`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-012/x1` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it and repairs it without a loss.

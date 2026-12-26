# xfs-4k-inv-inode-001-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: An inode's di_version is 3 on a filesystem with the CRC (v3inodes) feature and 1 or 2 on one without it. The rest of the volume is sound.

The break: Inode 131 (`/f`), byte 4 (byte 67076 of the image), 1 byte: `02`, was `03`.

Linux 7.3 refuses the volume. The kernel says: `Metadata corruption detected at xfs_buf_ioend, xfs_inode block 0x80 xfs_inode_buf_verify`. `xfs_repair` finds it and repairs it without a loss.

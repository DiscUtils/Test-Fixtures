# xfs-4k-inv-inode-035-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The size of a file was changed, and the checksum of its inode was not: the inode's bytes are not those that were written. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-035/f`), byte 56 (byte 67640 of the image), 8 bytes: `0000000000000003`, was `0000000000000006`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-035/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

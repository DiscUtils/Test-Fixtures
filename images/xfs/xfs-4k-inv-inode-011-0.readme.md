# xfs-4k-inv-inode-011-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The attribute fork of a file starts at byte 512 of its inode, which is where the inode ends. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-011/file`), byte 82 (byte 67666 of the image), 1 byte: `2a`, was `18`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-011/file` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

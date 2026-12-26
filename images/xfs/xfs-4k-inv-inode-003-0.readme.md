# xfs-4k-inv-inode-003-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: On a v5 filesystem every inode's di_ino equals its own inode number and its di_uuid equals sb_meta_uuid. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-003/f`), byte 0 (byte 67584 of the image), 512 bytes: the whole inode of `/cases/XFS-INV-INODE-003/g`, with that inode's number in byte 152.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-003/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

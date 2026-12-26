# xfs-4k-inv-inode-009-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: A regular file's data fork is never in LOCAL format, a directory whose size fits the fork is in LOCAL format, and a LOCAL data fork's di_size does not exceed the fork size. The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-INODE-009/d`), byte 5 (byte 78708741 of the image), 1 byte: `02`, was `01`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-INODE-009/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify_fork, inode 0x40080 dinode`. `xfs_repair` finds it, and its repair throws data away.

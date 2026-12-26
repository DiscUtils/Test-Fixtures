# xfs-4k-inv-symlink-006-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: A symlink whose di_nlink is non-zero has di_size above 0; a zero-length symlink exists only while unlinked (di_nlink 0) and awaiting inactivation. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-SYMLINK-006/link`), byte 56 (byte 67640 of the image), 8 bytes: `0000000000000000`, was `000000000000000a`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-SYMLINK-006/link` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

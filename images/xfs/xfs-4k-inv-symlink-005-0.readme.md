# xfs-4k-inv-symlink-005-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: The target of a symlink, local or remote, holds no NUL byte within its di_size bytes. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-SYMLINK-005/link`), byte 177 (byte 67761 of the image), 1 byte: `00`, was `61`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-SYMLINK-005/link` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_symlink_shortform_verify, inode 0x84 data fork`. `xfs_repair` finds it, and its repair throws data away.

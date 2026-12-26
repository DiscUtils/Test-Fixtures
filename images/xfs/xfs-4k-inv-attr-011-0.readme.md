# xfs-4k-inv-attr-011-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: A shortform attribute entry has at most one namespace bit (ROOT, SECURE, PARENT) set and never XFS_ATTR_INCOMPLETE. The rest of the volume is sound.

The break: Inode 128, byte 478 (byte 66014 of the image), 1 byte: `80`, was `02`.

Linux 7.3 refuses the volume. The kernel says: `Metadata corruption detected at xfs_attr_shortform_verify, inode 0x80 attr fork`. `xfs_repair` finds it, and its repair throws data away.

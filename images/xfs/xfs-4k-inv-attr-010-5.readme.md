# xfs-4k-inv-attr-010-5

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The first attribute of the root folder has a name of no letters. It lies wholly inside the list, so a check of the list's size finds nothing wrong. The rest of the volume is sound.

The break: Inode 128, byte 476 (byte 66012 of the image), 1 byte: `00`, was `0c`.

Linux 7.3 refuses the volume. The kernel says: `Metadata corruption detected at xfs_attr_shortform_verify, inode 0x80 attr fork`. `xfs_repair` finds it, and its repair throws data away.

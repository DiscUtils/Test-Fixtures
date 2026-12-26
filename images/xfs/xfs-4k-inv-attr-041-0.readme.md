# xfs-4k-inv-attr-041-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A shortform attribute fork's hdr.totsize is at least the size of the 4-byte header (struct xfs_attr_sf_hdr). The rest of the volume is sound.

The break: Inode 128 (`/`), byte 474 (byte 66010 of the image), 1 byte: `00`, was `02`. Inode 128 (`/`), byte 472 (byte 66008 of the image), 2 bytes: `0003`, was `001f`.

Linux 7.3 refuses the volume. The kernel says: `Metadata corruption detected at xfs_attr_shortform_verify, inode 0x80 attr fork`. `xfs_repair` finds it, and its repair throws data away.

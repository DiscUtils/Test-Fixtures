# xfs-4k-inv-attr-043-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: An attribute fork in extents or btree format maps file block 0, and that block holds the first leaf or the node root; no da node entry's before pointer is block 0. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-ATTR-043/f`), byte 368 (byte 67952 of the image), 8 bytes: `0000000000000200`, was `0000000000000000`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-043/f` fails (EUCLEAN). The kernel says: `Internal error !(flags & XFS_DABUF_MAP_HOLE_OK) at line 2778 of file fs/xfs/libxfs/xfs_da_btree.c`. `xfs_repair` finds it, and its repair throws data away.

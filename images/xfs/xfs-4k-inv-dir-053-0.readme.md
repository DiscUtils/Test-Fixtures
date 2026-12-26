# xfs-4k-inv-dir-053-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: The single directory block of a block-form directory is mapped at file offset 0 (XFS_DIR2_DATA_OFFSET). The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-DIR-053/d`), byte 176 (byte 78708912 of the image), 8 bytes: `0000000000000200`, was `0000000000000000`.

Linux 7.3 mounts, and an access fails: listing and opening of `/cases/XFS-INV-DIR-053/d` fails (EUCLEAN). The kernel says: `Internal error !(flags & XFS_DABUF_MAP_HOLE_OK) at line 2778 of file fs/xfs/libxfs/xfs_da_btree.c`. `xfs_repair` finds it, and its repair throws data away.

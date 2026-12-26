# xfs-4k-inv-bmap-007-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: The sibling pointers of the bmbt blocks of one level agree (the left sibling of a block is the block whose right sibling it is) and a parent key equals the first startoff of its child. The rest of the volume is sound.

The break: The block at filesystem block 25, byte 16 (byte 102416 of the image), 8 bytes: `0000000000000023`, was `000000000000001b`.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-BMAP-007/f` fails (EUCLEAN). The kernel says: `Internal error ir.loaded != ifp->if_nextents at line 1206 of file fs/xfs/libxfs/xfs_bmap.c`. `xfs_repair` finds it, and its repair throws data away.

# xfs-4k-inv-attr-022-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: In an attribute da tree every node entry's 'before' names a mapped block one level below its node (never the node itself, a block above it or a block beyond the fork), and the forw/back chain of the leaf level leads from the first leaf to the last without loops, each back pointing to the previous block. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 68 (byte 61508 of the image), 4 bytes: `000003e8`, was `00000001`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-022/f` fails (EUCLEAN). The kernel says: `Internal error !(flags & XFS_DABUF_MAP_HOLE_OK) at line 2778 of file fs/xfs/libxfs/xfs_da_btree.c`. `xfs_repair` finds it, and its repair throws data away.

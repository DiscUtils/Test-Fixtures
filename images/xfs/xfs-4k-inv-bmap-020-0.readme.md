# xfs-4k-inv-bmap-020-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: No pointer of a bmbt (a bb_leftsib, a bb_rightsib or an interior ptr) names the block itself or an ancestor of it. The rest of the volume is sound.

The break: The block at filesystem block 25, byte 16 (byte 102416 of the image), 8 bytes: `0000000000000019`, was `000000000000001b`.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-BMAP-020/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_btree_fsblock_verify, xfs_bmbt block 0xc8`. `xfs_repair` finds it, and its repair throws data away.

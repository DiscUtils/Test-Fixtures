# xfs-4k-inv-bmap-018-1

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A bmbt block that is not the inode root (interior or leaf) has bb_numrecs between 1 and the maxrecs of its level for the block size (leaf (block size - header) / 16: 251 on v5 4096-byte blocks). The rest of the volume is sound.

The break: The block at filesystem block 25, byte 6 (byte 102406 of the image), 2 bytes: `00fc`, was `0040`.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-BMAP-018/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_btree_fsblock_verify, xfs_bmbt block 0xc8`. `xfs_repair` finds it, and its repair throws data away.

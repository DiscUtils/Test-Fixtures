# xfs-4k-inv-bmap-006-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A bmbt block has the bmbt magic, on v5 a valid CRC32C, its own inode as owner, its own address as blkno and the filesystem uuid, and its bb_level is one below its parent's. The rest of the volume is sound.

The break: The block at filesystem block 25, byte 72 (byte 102472 of the image), 4024 bytes: the extents in the first leaf block of `/cases/XFS-INV-BMAP-006/g`. The block at filesystem block 25, byte 56 (byte 102456 of the image), 8 bytes: `0000000000000085`, was `0000000000000084`.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-BMAP-006/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_btree_lookup_get_block, xfs_bmbt block 0xc8`. `xfs_repair` finds it, and its repair throws data away.

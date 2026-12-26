# xfs-4k-inv-attr-002-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: On a v5 filesystem a da3 block (attr leaf or da node) has blkno equal to its own disk address in 512-byte units, owner equal to the inode number of the file whose attr fork holds it, and uuid equal to the filesystem's metadata UUID. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 0 (byte 61440 of the image), 4096 bytes: the block of attributes of `/cases/XFS-INV-ATTR-002/g`, with the place of its own in byte 16. The hash or attribute block at filesystem block 15, byte 16 (byte 61456 of the image), 8 bytes: `0000000000000078`, was `0000000000000070`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-002/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_attr3_leaf_read, xfs_attr3_leaf block 0x78`. `xfs_repair` finds it, and its repair throws data away.

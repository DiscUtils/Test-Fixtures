# xfs-4k-inv-dir-022-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: No child pointer of a da node names the block that holds the da root. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 32782, byte 68 (byte 78700612 of the image), 4 bytes: `00800000`, was `00800002`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-DIR-022/d/f0000100` fails (EUCLEAN), as do 249 more objects. The kernel says: `Internal error blkno == args->geo->leafblk at line 1837 of file fs/xfs/libxfs/xfs_da_btree.c`. `xfs_repair` finds it and repairs it without a loss.

# xfs-4k-inv-attr-031-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: No entry of a da node of an attr tree names the root block (file offset 0) in its before field. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 68 (byte 61508 of the image), 4 bytes: `00000000`, was `00000001`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-031/f` fails (EUCLEAN). The kernel says: `Internal error cursor->blkno == 0 at line 284 of file fs/xfs/xfs_attr_list.c`. `xfs_repair` finds it, and its repair throws data away.

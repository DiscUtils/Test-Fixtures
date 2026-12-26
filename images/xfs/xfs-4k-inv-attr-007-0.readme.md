# xfs-4k-inv-attr-007-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: The entries of an attr leaf block are in non-decreasing hashval order, and each hashval is the xfs_da_hashname hash of its name. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 80 (byte 61520 of the image), 4 bytes: `ffffffff`, was `00000061`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-007/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_attr3_leaf_verify, xfs_attr3_leaf block 0x78`. `xfs_repair` finds it, and its repair throws data away.

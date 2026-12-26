# xfs-4k-inv-attr-049-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A remote attribute leaf entry that does not carry XFS_ATTR_INCOMPLETE has a non-zero valueblk (the da block of its value; block 0 of the attr fork is the leaf or node root itself). The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 4068 (byte 65508 of the image), 4 bytes: `00000000`, was `00000001`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-049/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_attr3_leaf_verify, xfs_attr3_leaf block 0x78`. `xfs_repair` finds it, and its repair throws data away.

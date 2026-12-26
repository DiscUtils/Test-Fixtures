# xfs-4k-inv-attr-006-1

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: Each leaf entry's nameidx lies from firstused up to below the block size, its local name+value (or remote name) ends inside the block, and its namelen is not 0. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 3676 (byte 65116 of the image), 2 bytes: `0200`, was `0190`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-006/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_attr3_leaf_verify, xfs_attr3_leaf block 0x78`. `xfs_repair` finds it, and its repair throws data away.

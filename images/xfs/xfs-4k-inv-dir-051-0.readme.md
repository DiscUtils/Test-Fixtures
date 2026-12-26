# xfs-4k-inv-dir-051-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: In a leaf1 or leafn directory block the hashval of every leaf entry, stale entries included, is not greater than the hashval of the entry after it. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 32804, byte 80 (byte 78790736 of the image), 4 bytes: `ffffffff`, was `dc002e56`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-DIR-051/d/nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn...` fails (EUCLEAN), as do 19 more objects. The kernel says: `Metadata corruption detected at xfs_dir3_leaf_check_int, xfs_dir3_leaf1 block 0x25920`. `xfs_repair` finds it and repairs it without a loss.

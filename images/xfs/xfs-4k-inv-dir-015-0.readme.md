# xfs-4k-inv-dir-015-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The leaf block of a folder counts so many entries that they run over the table at its end. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 32804, byte 56 (byte 78790712 of the image), 2 bytes: `01f8`, was `0016`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-DIR-015/d/nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn...` fails (EUCLEAN), as do 19 more objects. The kernel says: `Metadata corruption detected at xfs_dir3_leaf_check_int, xfs_dir3_leaf1 block 0x25920`. `xfs_repair` finds it and repairs it without a loss.

# xfs-4k-inv-dir-013-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: The ftype byte of a directory data entry on a filesystem with ftype is below XFS_DIR3_FT_MAX (9): 0 (unknown) through 8 (whiteout) are defined. The rest of the volume is sound.

The break: Folder block 0, byte 107 (byte 78704747 of the image), 1 byte: `09`, was `01`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it and repairs it without a loss.

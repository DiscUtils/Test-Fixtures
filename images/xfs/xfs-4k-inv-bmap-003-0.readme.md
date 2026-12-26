# xfs-4k-inv-bmap-003-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: No extent record has blockcount 0. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-BMAP-003/f`), byte 184 (byte 67768 of the image), 8 bytes: `0000000001a00000`, was `0000000001a00001`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-BMAP-003/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_bmap_validate_extent_raw, inode 0x84 xfs_iformat_extents(2)`. `xfs_repair` finds it, and its repair throws data away.

# xfs-4k-inv-bmap-023-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 65536 blocks.

The volume breaks this rule: A data-fork extent of a realtime file lies inside the realtime device: startblock plus blockcount stays within the rt device, counted in rt blocks, and, with realtime groups, its first and last block are in one rtgroup. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-BMAP-023/f`), byte 184 (byte 67768 of the image), 8 bytes: `0000004000000100`, was `0000000000200100`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-BMAP-023/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_bmap_validate_extent_raw, inode 0x84 xfs_iformat_extents(2)`. `xfs_repair` finds it, and its repair throws data away.

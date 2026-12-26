# xfs-4k-inv-inode-075-5

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: Every extent record of a fork lies inside the filesystem (inside the realtime device for a realtime data fork): startblock and startblock+blockcount-1 are valid block numbers of one AG, and startblock+blockcount does not wrap; with an rt superblock, no realtime data fork maps rt extent 0 of rtgroup 0. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-075/f`), byte 176 (byte 67760 of the image), 16 bytes: `0000000000000000000000095fc00004`, was `00000000000000000000000003000004`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-075/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_bmap_validate_extent_raw, inode 0x84 xfs_iformat_extents(2)`. `xfs_repair` finds it, and its repair throws data away.

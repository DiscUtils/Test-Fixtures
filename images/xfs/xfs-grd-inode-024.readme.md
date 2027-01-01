# xfs-grd-inode-024

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 4096 blocks, clean.

The volume breaks this rule: Every extent record of a fork lies inside the filesystem (inside the realtime device for a realtime data fork): startblock and startblock+blockcount-1 are valid block numbers of one AG, and startblock+blockcount does not wrap; with an rt superblock, no realtime data fork maps rt extent 0 of rtgroup 0. The rest of the volume is sound.

The break: The block at filesystem block 13, byte 664 (byte 53912 of the image), 16 bytes: `000000000000a0000000001b63000001`, was `000000000000a000000000000b800001`.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-INODE-075/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_bmap_validate_extent_raw, inode 0x85 xfs_iread_extents(2)`. `xfs_repair` finds it, and its repair throws data away.

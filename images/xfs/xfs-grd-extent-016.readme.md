# xfs-grd-extent-016

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: No extent record has blockcount 0. The rest of the volume is sound.

The break: The leaf of the extent tree of `/cases/XFS-INV-BMAP-003/f` (filesystem block 13), byte 512 (byte 53760 of the image), 512 bytes: zeros, was the end of record 30 and records 31 to 59.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-BMAP-003/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_bmap_validate_extent_raw, inode 0x85 xfs_iread_extents(2)`. `xfs_repair` finds it, and its repair throws data away.

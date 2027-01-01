# xfs-grd-dir-046

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: Every inode number stored in a directory (shortform parent and entries, block or data entry inumber) is a valid directory inode number: nonzero, its AG below agcount, its inode inside the AG, and not a metadata inode. The rest of the volume is sound.

The break: Folder block /bd@0, byte 664 (byte 78693016 of the image), 8 bytes: `000000000014b087`, was `0000000000080091`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-INV-DIR-005/bd` fails (EUCLEAN). The kernel says: `Metadata corruption detected at __xfs_dir3_data_check, xfs_dir3_block block 0x25860`. `xfs_repair` finds it, and its repair throws data away.

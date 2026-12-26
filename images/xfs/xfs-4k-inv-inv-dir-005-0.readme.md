# xfs-4k-inv-inv-dir-005-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: Every inode number stored in a directory (shortform parent and entries, block or data entry inumber) is a valid directory inode number: nonzero, its AG below agcount, its inode inside the AG, and not a metadata inode. The rest of the volume is sound.

The break: Folder block /bd@0, byte 96 (byte 78704736 of the image), 8 bytes: `ffffffffffffffff`, was `0000000000040081`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-INV-DIR-005/bd` fails (EUCLEAN). The kernel says: `Metadata corruption detected at __xfs_dir3_data_check, xfs_dir3_block block 0x25878`. `xfs_repair` finds it, and its repair throws data away.

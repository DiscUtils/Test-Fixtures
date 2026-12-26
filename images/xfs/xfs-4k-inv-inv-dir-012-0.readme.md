# xfs-4k-inv-inv-dir-012-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: In a block-form directory the leaf entries are in non-decreasing hashval order and every leaf entry's hashval is the xfs_da_hashname of the data entry its address points at. The rest of the volume is sound.

The break: Folder block /d@0, byte 4080 (byte 78696432 of the image), 4 bytes: `ffffffff`, was `a64ada1d`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-INV-DIR-012/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at __xfs_dir3_data_check, xfs_dir3_block block 0x25860`. `xfs_repair` finds it, and its repair throws data away.

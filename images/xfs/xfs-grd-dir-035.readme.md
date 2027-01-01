# xfs-grd-dir-035

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: In a block-form directory block the tail count is below the maximum number of leaf entries a block holds, and the data area ends before the leaf array (xfs_dir3_data_end_offset is nonzero). The rest of the volume is sound.

The break: Folder block 0, byte 4088 (byte 78696440 of the image), 4 bytes: `0000ffff`, was `00000017`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-DIR-010/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at __xfs_dir3_data_check, xfs_dir3_block block 0x25860`. `xfs_repair` finds it, and its repair throws data away.

# xfs-4k-inv-inobt-002-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, ftype, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: An inobt or finobt record's ir_startino and ir_startino + 63 are valid inode numbers of the AG, ir_count is 4..64 and ir_freecount is at most 64. The rest of the volume is sound.

The break: AG 0 block 3, byte 104 (byte 12392 of the image), 4 bytes: `ffffffc0`, was `00000140`.

Linux 7.3 mounts and reports nothing. The kernel says: `inobt record corruption in AG 0 detected at xfs_inobt_check_irec!`. `xfs_repair` finds it and repairs it without a loss.

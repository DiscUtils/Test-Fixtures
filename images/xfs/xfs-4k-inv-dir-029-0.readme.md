# xfs-4k-inv-dir-029-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: No directory entry other than '.' names the directory's own inode, except the '..' of the root directory (sb_rootino) and of the metadata directory root (sb_metadirino), which name the directory itself. The rest of the volume is sound.

The break: Folder block 0, byte 96 (byte 78704736 of the image), 8 bytes: `0000000000040080`, was `0000000000040081`. Folder block 0, byte 107 (byte 78704747 of the image), 1 byte: `02`, was `01`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-DIR-029/d/ab` fails (ELOOP). `xfs_repair` finds it, and its repair throws data away.

# xfs-4k-inv-inode-086-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: The rightmost leaf block of a bmbt has bb_rightsib NULLFSBLOCK (all ones). The rest of the volume is sound.

The break: The block at filesystem block 27, byte 16 (byte 110608 of the image), 8 bytes: `0000000000000001`, was `ffffffffffffffff`.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-INODE-086/f` fails (EUCLEAN). The kernel says: `Metadata CRC error detected at xfs_bmbt_read_verify, xfs_bmbt block 0x8`. `xfs_repair` finds it, and its repair throws data away.

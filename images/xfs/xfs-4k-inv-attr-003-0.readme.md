# xfs-4k-inv-attr-003-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: On a v5 filesystem the crc field of an attr leaf, da node or remote value block holds the CRC32C of the block with that field taken as zero. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 3680 (byte 65120 of the image), 8 bytes: `6368616e67656421`, was `7676767676767676`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-003/f` fails (EUCLEAN). The kernel says: `Metadata CRC error detected at xfs_attr3_leaf_read_verify, xfs_attr3_leaf block 0x78`. `xfs_repair` finds it, and its repair throws data away.

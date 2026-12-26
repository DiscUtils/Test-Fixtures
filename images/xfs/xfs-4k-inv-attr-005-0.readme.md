# xfs-4k-inv-attr-005-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: In an attr leaf block firstused lies between the header size and the block size, the entry array (header + count * 8) ends at or before firstused, usedbytes equals the bytes of the name+value records in use (the 8-byte entry array is not counted), and every freemap base and size is a multiple of 4 that stays inside the block. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 56 (byte 61496 of the image), 2 bytes: `0258`, was `0002`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-005/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_attr3_leaf_verify, xfs_attr3_leaf block 0x78`. `xfs_repair` finds it, and its repair throws data away.

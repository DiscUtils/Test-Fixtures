# xfs-4k-inv-attr-001-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: A da node block of an attribute tree has level 1 to XFS_DA_NODE_MAXDEPTH - 1 (4) and count 1 to the block's node_ents ((blocksize - header size) / 8: 504 at 4096-byte blocks on v5). The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 56 (byte 61496 of the image), 2 bytes: `0000`, was `0003`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-001/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_da3_node_verify, xfs_da3_node block 0x78`. `xfs_repair` finds it, and its repair throws data away.

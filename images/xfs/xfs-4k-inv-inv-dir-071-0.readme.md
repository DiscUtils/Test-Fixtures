# xfs-4k-inv-inv-dir-071-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: In leaf form the leaf1 block is the last block of the directory (nothing is mapped after XFS_DIR2_LEAF_OFFSET plus one block); in node form the children of a level-1 da node are LEAFN blocks and the children of a deeper node are da nodes. The rest of the volume is sound.

The break: Da child 8388610, byte 8 (byte 78835720 of the image), 2 bytes: `febe`, was `d2ff`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INV-DIR-071/d/file200` fails (EUCLEAN), as do 264 more objects. The kernel says: `Metadata corruption detected at xfs_da3_node_verify, xfs_da3_node block 0x25978`. `xfs_repair` finds it and repairs it without a loss.

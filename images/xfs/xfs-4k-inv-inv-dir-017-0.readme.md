# xfs-4k-inv-inv-dir-017-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: A da node block has level between 1 and XFS_DA_NODE_MAXDEPTH (5) and a count between 1 and the block's node capacity (geo->node_ents); the root's level equals the tree depth. The rest of the volume is sound.

The break: Da root, byte 12 (byte 78696460 of the image), 2 bytes: `0000`, was `0002`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INV-DIR-017/d/file000` fails (EUCLEAN), as do 519 more objects. The kernel says: `Metadata corruption detected at xfs_da3_node_verify, xfs_da3_node block 0x25868`. `xfs_repair` finds it and repairs it without a loss.

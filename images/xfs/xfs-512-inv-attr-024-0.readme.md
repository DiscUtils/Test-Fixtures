# xfs-512-inv-attr-024-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 4 with 512-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 32768 blocks, clean.

The volume breaks this rule: Each before field of an attr da node entry names a mapped block of the attr fork that is a da node one level below the node (level 1: an attr leaf), never an unmapped file block or a block of another kind. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 20 (byte 7700 of the image), 4 bytes: `00000001`, was `00000041`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-024/f` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_attr_node_list_lookup, xfs_attr3_leaf block 0xe`. `xfs_repair` finds it, and its repair throws data away.

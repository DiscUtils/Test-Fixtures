# xfs-4k-inv-inv-dir-016-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: In a leaf block (leaf1 or leafn) hdr.count is at most the block's capacity (geo->leaf_max_ents) and does not reach into the bests of a leaf1 block; hdr.stale is at most hdr.count and equals the number of entries with address 0 (XFS_DIR2_NULL_DATAPTR). The rest of the volume is sound.

The break: Leaf block /d, byte 12 (byte 78696460 of the image), 2 bytes: `01ff`, was `0016`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INV-DIR-016/d/10xxxxxxxxxxxxxxxxxxxxxxxxxxxxx...` fails (EUCLEAN), as do 19 more objects. The kernel says: `Metadata corruption detected at xfs_dir3_leaf_check_int, xfs_dir3_leaf1 block 0x25868`. `xfs_repair` finds it and repairs it without a loss.

# xfs-4k-inv-reflink-027-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: Blocks mapped by an attribute fork extent belong to that fork alone: no other extent of any inode or fork maps them and no refcount record covers them, since only data fork extents are shared by reflink. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-REFLINK-027/F`), byte 376 (byte 67960 of the image), 8 bytes: `0000000003000001`, was `0000000001e00001`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-REFLINK-027/F` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_da3_node_read_verify, xfs_da3_node block 0xc0`. `xfs_repair` finds it, and its repair throws data away.

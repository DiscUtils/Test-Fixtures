# xfs-4k-inv-inobt-017-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, ftype, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: An inode number stored in a directory entry (or a parent field) names an inode of an inobt record that is backed by blocks: the inode's group of 4 is not a hole (its ir_holemask bit is clear) in a sparse inode chunk, and the inode is allocated. The rest of the volume is sound.

The break: AG 0 block 3, byte 60 (byte 12348 of the image), 2 bytes: `ff00`, was `0000`. AG 0 block 3, byte 62 (byte 12350 of the image), 1 byte: `20`, was `40`. AG 0 block 3, byte 63 (byte 12351 of the image), 1 byte: `1c`, was `3c`. AGI 0, byte 16 (byte 1040 of the image), 4 bytes: `00000020`, was `00000040`. AGI 0, byte 28 (byte 1052 of the image), 4 bytes: `0000001c`, was `0000003c`. Superblock 0, byte 128 (byte 128 of the image), 8 bytes: `0000000000000060`, was `0000000000000080`. 2 more places of the same kind.

Linux 7.3 mounts the volume: `lstat` of `/f` fails (ENOENT). `xfs_repair` finds it, and its repair throws data away.

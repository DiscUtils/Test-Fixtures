# xfs-4k-inv-inv-dir-007-4

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A v5 directory block header carries the CRC32C of its block, blkno equal to the block's own disk address, the superblock's metadata uuid, and the directory inode number as owner. The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-INV-DIR-007/a`), byte 176 (byte 78708912 of the image), 16 bytes: `00000000000000000000002801e00001`, was `00000000000000000000001001e00001`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-INV-DIR-007/a` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dir3_block_read, xfs_dir3_block block 0x6b078`. `xfs_repair` finds it, and its repair throws data away.

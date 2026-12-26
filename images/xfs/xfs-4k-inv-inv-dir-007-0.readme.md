# xfs-4k-inv-inv-dir-007-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A v5 directory block header carries the CRC32C of its block, blkno equal to the block's own disk address, the superblock's metadata uuid, and the directory inode number as owner. The rest of the volume is sound.

The break: Folder block /bd@0, byte 96 (byte 78704736 of the image), 8 bytes: `0000000000040082`, was `0000000000040081`. Folder block /bd@0, byte 136 (byte 78704776 of the image), 8 bytes: `0000000000040081`, was `0000000000040082`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-INV-DIR-007/bd` fails (EUCLEAN). The kernel says: `Metadata CRC error detected at xfs_dir3_block_read_verify, xfs_dir3_block block 0x25878`. `xfs_repair` finds it, and its repair throws data away.

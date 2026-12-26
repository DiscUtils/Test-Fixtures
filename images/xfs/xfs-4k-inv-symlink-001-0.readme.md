# xfs-4k-inv-symlink-001-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: On a v5 volume each extent (contiguous mapping) of a remote symlink starts with one xfs_dsymlink_hdr whose sl_magic is XSLM (0x58534c4d), whose CRC32C at sl_crc matches the whole extent, whose sl_uuid equals the superblock metadata UUID, whose sl_blkno equals the disk address of the extent's first block and whose sl_owner is the number of the symlink inode. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 0 (byte 61440 of the image), 4096 bytes: the block with the target of `/cases/XFS-INV-SYMLINK-001/other`, with the place of its own in byte 40. The hash or attribute block at filesystem block 15, byte 40 (byte 61480 of the image), 8 bytes: `0000000000000078`, was `0000000000000070`.

Linux 7.3 mounts, and an access fails: `readlink` of `/cases/XFS-INV-SYMLINK-001/link` fails (EUCLEAN). The kernel says: `symlink header does not match required off/len/owner (0x0/0x1f4,0x84)`. `xfs_repair` finds it, and its repair throws data away.

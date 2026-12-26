# xfs-1k-inv-symlink-010-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 1024-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A remote symlink's data fork maps, from file offset 0 without a hole, at least xfs_symlink_blocks(di_size) blocks. The rest of the volume is sound.

The break: Inode 68 (`/cases/XFS-INV-SYMLINK-010/link`), byte 56 (byte 34872 of the image), 8 bytes: `00000000000003e8`, was `00000000000001f4`. The hash or attribute block at filesystem block 31, byte 8 (byte 31752 of the image), 4 bytes: `000003c8`, was `000001f4`. The hash or attribute block at filesystem block 31, byte 556 (byte 32300 of the image), 468 bytes: `Z` in each.

Linux 7.3 mounts, and an access fails: `readlink` of `/cases/XFS-INV-SYMLINK-010/link` fails (EUCLEAN). The kernel says: `xfs_buf_map_verify: daddr 0xfffffffffffc out of range, EOFS 0x40000`. `xfs_repair` finds it, and its repair throws data away.

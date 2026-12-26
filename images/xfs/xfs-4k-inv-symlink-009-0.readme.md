# xfs-4k-inv-symlink-009-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: On v5 the one xfs_dsymlink_hdr at the start of each extent (contiguous mapping) of a remote symlink has sl_offset equal to the byte offset in the target of the extent's first target byte, sl_bytes equal to the target bytes held in the whole extent (the smaller of extent bytes - 56 and the bytes left), sl_offset + sl_bytes below 1024, and a non-zero sl_owner equal to the symlink inode. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 8 (byte 61448 of the image), 4 bytes: `00000150`, was `00000151`.

Linux 7.3 mounts, and an access fails: `readlink` of `/cases/XFS-INV-SYMLINK-009/link` fails (EUCLEAN). The kernel says: `symlink header does not match required off/len/owner (0x0/0x151,0x84)`. `xfs_repair` finds it, and its repair throws data away.

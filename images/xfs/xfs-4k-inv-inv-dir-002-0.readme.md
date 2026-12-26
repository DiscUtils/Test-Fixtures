# xfs-4k-inv-inv-dir-002-0

**Facts** (generated from the build log and the tally): a 3 TiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A shortform directory's i8count equals the number of 64-bit inode numbers among its parent and entries: nonzero only when some inode number exceeds 0xFFFFFFFF, zero otherwise. The rest of the volume is sound.

The break: Inode 6442451072 (`/cases/XFS-INV-INV-DIR-002/d2`), byte 177 (byte 2473901228209 of the image), 1 byte: `00`, was `01`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-INV-DIR-002/d2` fails (EUCLEAN). The kernel says: `Internal error !ino_ok at line 225 of file fs/xfs/libxfs/xfs_dir2.c`. `xfs_repair` finds it, and its repair throws data away.

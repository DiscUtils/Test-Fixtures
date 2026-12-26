# xfs-4k-inv-dir-050-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A name in a folder leads to the inode of the realtime bitmap. The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-DIR-050/d`), byte 187 (byte 78708923 of the image), 4 bytes: `00000081`, was `00040081`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-DIR-050/d` fails (EUCLEAN). The kernel says: `Internal error !ino_ok at line 225 of file fs/xfs/libxfs/xfs_dir2.c`. `xfs_repair` finds it, and its repair throws data away.

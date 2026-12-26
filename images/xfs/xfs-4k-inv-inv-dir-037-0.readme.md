# xfs-4k-inv-inv-dir-037-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: No name stored in a shortform directory entry contains a '/' or a NUL byte (xfs_dir2_namecheck). The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-INV-DIR-037/d`), byte 185 (byte 78708921 of the image), 1 byte: `2f`, was `61`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-INV-DIR-037/d` fails (EUCLEAN). The kernel says: `Internal error !xfs_dir2_namecheck(sfep->name, sfep->namelen) at line 119 of file fs/xfs/xfs_dir2_readdir.c`. `xfs_repair` finds it, and its repair throws data away.

# xfs-4k-inv-inv-dir-047-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: In a directory data entry (block, leaf or node form) namelen is at least 1 and the name holds no '/' or NUL byte. The rest of the volume is sound.

The break: Folder block /d@0, byte 105 (byte 78704745 of the image), 1 byte: `2f`, was `31`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-INV-DIR-047/d` fails (EUCLEAN). The kernel says: `Internal error !xfs_dir2_namecheck(dep->name, dep->namelen) at line 469 of file fs/xfs/xfs_dir2_readdir.c`. `xfs_repair` finds it, and its repair throws data away.

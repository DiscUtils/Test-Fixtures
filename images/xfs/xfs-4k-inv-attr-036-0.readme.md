# xfs-4k-inv-attr-036-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The name of an attribute of the root folder is a single zero byte. A program that ends names at a zero shows an attribute without a name. The rest of the volume is sound.

The break: Inode 128 (`/`), byte 500 (byte 66036 of the image), 1 byte: `00`, was `61`.

Linux 7.3 mounts the volume: listing the attributes of `/` fails (EUCLEAN). The kernel says: `Internal error !xfs_attr_namecheck(sfe->flags, sfe->nameval, sfe->namelen) at line 84 of file fs/xfs/xfs_attr_list.c`. `xfs_repair` finds it, and its repair throws data away.

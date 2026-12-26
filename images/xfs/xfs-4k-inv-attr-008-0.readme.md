# xfs-4k-inv-attr-008-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

An attribute belongs to two namespaces at once. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 86 (byte 61526 of the image), 1 byte: `07`, was `01`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-008/f` fails (EUCLEAN). The kernel says: `Internal error !xfs_attr_namecheck(entry->flags, name, namelen) at line 516 of file fs/xfs/xfs_attr_list.c`. `xfs_repair` finds it, and its repair throws data away.

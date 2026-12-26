# xfs-4k-inv-attr-014-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: A remote attribute entry (not INCOMPLETE) has a nonzero valueblk and a valuelen of at most 65536 whose blocks (payload per block: blocksize on v4, blocksize - 56 on v5) are all mapped in the attr fork from file block valueblk. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 15, byte 4068 (byte 65508 of the image), 4 bytes: `00000064`, was `00000001`.

Linux 7.3 mounts, and an access fails: reading the attribute `user.a` of `/cases/XFS-INV-ATTR-014/f` fails (EUCLEAN). The kernel says: `xfs_buf_map_verify: daddr 0xfffffffffff0 out of range, EOFS 0x40000`. `xfs_repair` finds it, and its repair throws data away.

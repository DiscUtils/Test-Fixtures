# xfs-4k-inv-inode-014-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: On an in-use inode di_nextents plus di_anextents is at most di_nblocks, and on a v3 inode whose data fork is not META_BTREE, di_nblocks non-zero implies at least one extent. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-014/file`), byte 76 (byte 67660 of the image), 4 bytes: `00000000`, was `00000001`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INODE-014/file` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

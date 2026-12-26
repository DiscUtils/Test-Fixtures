# xfs-4k-inv-dir-032-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 65536 blocks.

The volume breaks this rule: On a metadir filesystem, an entry of a regular (non-metadata) directory does not name a metadata-directory inode, and an entry of a metadata directory does not name a non-metadata inode. The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-DIR-032/d`), byte 186 (byte 78708922 of the image), 1 byte: `02`, was `01`. Inode 262272 (`/cases/XFS-INV-DIR-032/d`), byte 187 (byte 78708923 of the image), 4 bytes: `000a0080`, was `00040081`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-DIR-032/d/a` fails (EUCLEAN). The kernel says: `Internal error xfs_is_metadir_inode(*ipp) at line 561 of file fs/xfs/xfs_inode.c`. `xfs_repair` finds it, and its repair throws data away.

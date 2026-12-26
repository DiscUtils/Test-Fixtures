# xfs-4k-inv-metadir-083-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: Every allocated, linked inode with XFS_DIFLAG2_METADATA set is sb_metadirino or is named by an entry of the metadata directory tree. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-METADIR-083/f`), byte 2 (byte 67586 of the image), 2 bytes: `8000`, was `81a4`. Inode 132 (`/cases/XFS-INV-METADIR-083/f`), byte 90 (byte 67674 of the image), 2 bytes: `20e8`, was `0000`. Inode 132 (`/cases/XFS-INV-METADIR-083/f`), byte 120 (byte 67704 of the image), 8 bytes: `0000000000000038`, was `0000000000000018`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-METADIR-083/f` fails (EUCLEAN). The kernel says: `Internal error xfs_is_metadir_inode(*ipp) at line 561 of file fs/xfs/xfs_inode.c`. `xfs_repair` reports it and does not repair it.

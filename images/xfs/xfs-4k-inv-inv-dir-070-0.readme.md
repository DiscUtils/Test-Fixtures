# xfs-4k-inv-inv-dir-070-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A shortform directory holds exactly count entries, each entry (namelen, offset, name, ftype, inumber) lies inside the data fork, and the last ends exactly at di_size. The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-INV-DIR-070/d`), byte 182 (byte 78708918 of the image), 1 byte: `15`, was `01`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-INV-DIR-070/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dir2_sf_verify, inode 0x40080 data fork`. `xfs_repair` finds it, and its repair throws data away.

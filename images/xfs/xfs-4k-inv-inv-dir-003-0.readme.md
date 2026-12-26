# xfs-4k-inv-inv-dir-003-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: Every shortform entry has namelen of at least 1, and its stored offset is not below the first-entry offset (data_first_offset), nor below the previous entry's offset plus the data-block entry size of the previous entry (xfs_dir2_data_entsize of its namelen). The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-INV-DIR-003/d`), byte 182 (byte 78708918 of the image), 1 byte: `00`, was `01`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-INV-DIR-003/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dir2_sf_verify, inode 0x40080 data fork`. `xfs_repair` finds it, and its repair throws data away.

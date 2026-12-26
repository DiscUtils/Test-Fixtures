# xfs-4k-inv-inv-dir-001-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A shortform directory's header count equals the number of entries that follow, and the entry list ends exactly at di_size inside the inode's literal area. The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-INV-DIR-001/d`), byte 176 (byte 78708912 of the image), 1 byte: `03`, was `02`. Inode 262272 (`/cases/XFS-INV-INV-DIR-001/d`), byte 200 (byte 78708936 of the image), 1 byte: `01`, was `00`. Inode 262272 (`/cases/XFS-INV-INV-DIR-001/d`), byte 201 (byte 78708937 of the image), 2 bytes: `0080`, was `0000`. Inode 262272 (`/cases/XFS-INV-INV-DIR-001/d`), byte 203 (byte 78708939 of the image), 1 byte: `6d`, was `00`. Inode 262272 (`/cases/XFS-INV-INV-DIR-001/d`), byte 204 (byte 78708940 of the image), 1 byte: `01`, was `00`. Inode 262272 (`/cases/XFS-INV-INV-DIR-001/d`), byte 205 (byte 78708941 of the image), 4 bytes: `00040081`, was `00000000`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-INV-DIR-001/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dir2_sf_verify, inode 0x40080 data fork`. `xfs_repair` finds it and repairs it without a loss.

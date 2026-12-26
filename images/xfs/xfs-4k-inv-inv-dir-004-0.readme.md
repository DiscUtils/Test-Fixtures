# xfs-4k-inv-inv-dir-004-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A shortform entry on a filesystem with the FTYPE feature stores an ftype byte below XFS_DIR3_FT_MAX (9) after its name, and none on a filesystem without FTYPE. The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-INV-DIR-004/d`), byte 186 (byte 78708922 of the image), 1 byte: `09`, was `01`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it and repairs it without a loss.

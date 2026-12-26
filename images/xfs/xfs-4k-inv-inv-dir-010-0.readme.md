# xfs-4k-inv-inv-dir-010-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: Every live data entry has namelen of at least 1, stays inside the data area, and ends with a tag equal to its own offset in the block. The rest of the volume is sound.

The break: Folder block /bd@0, byte 104 (byte 78704744 of the image), 1 byte: `ff`, was `02`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-INV-DIR-010/bd` fails (EUCLEAN). The kernel says: `Metadata corruption detected at __xfs_dir3_data_check, xfs_dir3_block block 0x25878`. `xfs_repair` finds it, and its repair throws data away.

# xfs-4k-inv-dir-042-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

An unused piece in a folder block is 8 bytes shorter than the gap that it stands for. The rest of the volume is sound.

The break: Folder block 0, byte 338 (byte 78704978 of the image), 2 bytes: `0008`, was `0010`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-DIR-042/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at __xfs_dir3_data_check, xfs_dir3_block block 0x25878`. `xfs_repair` finds it, and its repair throws data away.

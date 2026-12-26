# xfs-4k-inv-dir-042-1

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A block of a folder has an unused entry with length 0. A program that walks the block adds the length to its place without looking at it, stays where it is and never ends. Linux refuses the block, so the folder cannot be listed; xfs_repair rebuilds the folder. The image of DIR-042 element 0 has a length that is wrong but not 0: there a careless program goes on at a wrong place instead of hanging.

The break: Folder block 0, byte 338 (byte 78704978 of the image), 2 bytes: `0000`, was `0010`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-DIR-042/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at __xfs_dir3_data_check, xfs_dir3_block block 0x25878`. `xfs_repair` finds it, and its repair throws data away.

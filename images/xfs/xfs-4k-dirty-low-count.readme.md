# xfs-4k-dirty-low-count

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The volume of `xfs-4k-dirty-big-counts` with one edit: the last logged inode of `/cases/XFS-LOG-178/subject` counts one extent (byte 24, 8 bytes, 1 for 2), and the record's checksum is right again. A replay stores the count as it is logged, so the file keeps its size of 12288 bytes and its first 4096 bytes, and zeros follow. A reader that takes the older count finds no extent, and all of the file reads as zeros. After a replay `xfs_repair` reports what the edit leaves behind: the inode counts two blocks, and the second one belongs to nobody.

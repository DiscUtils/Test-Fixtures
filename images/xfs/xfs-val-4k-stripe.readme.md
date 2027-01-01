# xfs-val-4k-stripe

**Facts** (generated from the build log and the tally): a 600 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume with a stripe unit of 256 KiB and a width of four. The first inode chunk begins at a stripe unit, so the root inode has the number 512 and not the usual 128.

A reader that computes the root inode's number in place of reading it from the superblock finds no directory. The stripe values are hints for writers; files read as usual.

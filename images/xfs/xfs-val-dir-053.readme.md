# xfs-val-dir-053

**Facts** (generated from the build log and the tally): a 5 TiB image; XFS version 5 with 1024-byte blocks, 512-byte sectors, 512-byte inodes, 10 allocation groups; features attr2, bigtime, crc, exchrange, ftype, lazysbcount, metadir, nrext64, parent, projid32; an internal log of 65536 blocks, clean.

A folder held in its inode with 8-byte inode numbers, where the top byte of the number of one entry is 1.

A reader that takes all 64 bits as the inode number finds no such inode and shows the entry as broken.

Linux masks the number with 56 bits and opens the file.

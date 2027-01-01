# xfs-val-1k-bmap

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 1024-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 65536 blocks, clean.

A file written one block at every other block, on blocks of 1 KiB. Its map has three levels: the root in the inode, blocks of keys and pointers, and the leaves.

A block of 1 KiB holds fewer keys than one of 4 KiB, so the pointers start at another place. A reader that has that place as a constant, or that takes the root's pointers for leaves, loses most of the file.

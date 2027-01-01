# xfs-val-1k-huge

**Facts** (generated from the build log and the tally): a 5 TiB image; XFS version 5 with 1024-byte blocks, 512-byte sectors, 512-byte inodes, 10 allocation groups; features attr2, bigtime, crc, exchrange, ftype, lazysbcount, metadir, nrext64, parent, projid32; an internal log of 65536 blocks, clean.

A disk of 5 TiB with blocks of 1 KiB in ten allocation groups of 512 GiB. From the fifth group on inode numbers need more than 32 bits, and from the ninth on block numbers do. Almost all of the disk was never written.

The files were laid out so that a number cut to its low 32 bits is still valid: it names another file, or a block of another file. A reader that cuts gives wrong content here without an error. One file has the inode number 0xffffffff, the largest that fits into 32 bits. It is the last inode of the fourth group.

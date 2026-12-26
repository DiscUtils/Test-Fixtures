# xfs-4k-dir-large

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Folders so large that their names are found through a tree, in the forms that only size and removal give: a hole where a whole block of names was removed, a block of free space counts that is full, and one that is missing between two others. One folder has its extents in the inode, another in a tree.

All names of a folder are links to one empty file, and the volume has no parent pointers, which keeps the image small. A reader that takes the first block of a folder for the whole folder loses most of the names.

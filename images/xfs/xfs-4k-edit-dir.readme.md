# xfs-4k-edit-dir

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A folder in block form with no names left but `.` and `..`. The driver turns such a folder into the short form, so it was made by an edit of a folder of 40 links to one file.

The rest of the block is one free region. A reader that expects a name after the two entries, or a list of hashes longer than two, fails; the folder is empty.

# xfs-4k-edit-orphans

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Two files that have lost all their links and hang on an unlinked list of their allocation group, one after the other, while the log is clean. A crash normally leaves such inodes together with a dirty log. The directory still names both, because the image was made by edits.

A reader that only reads can show the files; it should not take the list for damage. The Linux driver notices the list and works it off.

# xfs-val-4k-attr-dir

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Attribute lists and folders at the edges of their forms: a leaf block that is full to the last byte, names that share a hash, holes left by removed names, trees with one and with two levels above the leaves, and names of 255 bytes. In the largest folders all names are links to one file.

One file has so many names that the parent pointers in its attributes need a tree of their own.

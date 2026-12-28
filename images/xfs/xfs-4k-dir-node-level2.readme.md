# xfs-4k-dir-node-level2

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

One folder with so many names that its hash index has a node above the nodes above the leaves. The names are hard links to three files, so the volume needs few inodes.

A listing goes through the data blocks and never sees the index. A reader that looks a name up goes down it, and one that expects one level of nodes takes a node for a leaf and finds nothing.

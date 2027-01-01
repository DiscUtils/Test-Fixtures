# xfs-val-ag-009

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

A small volume whose per-group trees have grown past one block. Some groups hold many short free extents, many inodes of which only a few files remain, and many shared and owned blocks, so the free space, inode, reverse map and reference count trees have a root above leaves; some leaves are full, and in one group the two free space trees differ in height. One file's attribute block map is itself a tree. A tool that reads only a tree's root, takes it for a leaf, or refuses a full leaf goes wrong. Most of these do not change what a file reader returns.

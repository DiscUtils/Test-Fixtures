# xfs-val-512-v4

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 512-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 131072 blocks, clean.

A version 4 volume with blocks of 512 bytes and inodes of 256: free space trees of more than one level, an attribute leaf of one block, a symbolic link whose target takes two blocks, and two files with attributes in a B-tree of names. One has 62 attributes, a leaf each, so that its only node is full; the other has 70, so that a second level of nodes stands above. A reader that follows only the first child of a node misses most of the attributes.

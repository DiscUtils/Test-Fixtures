# xfs-4k-no-reflink

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A version 5 volume whose files cannot share blocks: there is no reference count tree, and the fields for its root in the group headers are zero.

A reader gets this wrong when it opens that tree without looking at the feature bit.

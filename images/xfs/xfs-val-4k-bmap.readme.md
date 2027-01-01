# xfs-val-4k-bmap

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Files written one block at every other block, so that each block is an extent of its own and the block map leaves the inode. Some maps have an interior level between the root and the leaves; one root has only two children, another has as many as its place in the inode holds. One file's attributes, written in turn with a second file's data, make the attribute fork a B-tree; in another file both forks are B-trees.

A reader can get these wrong by assuming that the root points straight at leaves, by placing an interior block's pointers right after the keys in use, by sizing a root from the whole inode and not from its own fork, or by taking the holes for data. The file `spacer` is only there to keep the attribute blocks apart.

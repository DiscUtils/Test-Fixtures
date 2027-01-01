# xfs-val-4k-no-parent

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume without parent pointers, so that an inode can use its whole space for data. It holds symlinks whose targets lie in the inode (one fills it exactly, one shares it with an attribute) and one that an attribute pushed out to a block although its length would fit; files without an attribute fork whose extent list or B-tree root uses the whole space; and a short directory with a 255-byte and a 1-byte name.

A reader can get these wrong by assuming that every inode has an attribute fork, by giving the data fork a fixed size, or by deciding from a symlink's length whether it is inline.

# xfs-1k-huge-edit

**Facts** (generated from the build log and the tally): a 5 TiB image; XFS version 5 with 1024-byte blocks, 512-byte sectors, 512-byte inodes, 10 allocation groups; features attr2, bigtime, crc, exchrange, ftype, lazysbcount, metadir, nrext64, parent, projid32; an internal log of 65536 blocks, clean.

In a folder that is stored in its inode with 8-byte inode numbers, the top byte of one number was set by an edit. Linux uses the low 56 bits only, so the entry still names its file.

The disk has 5 TiB, as inode numbers of more than 32 bits need a large volume. A reader that takes all 64 bits does not find the file.

# xfs-4k-v4-edit-inode

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

Version 4 inodes with fields that today's writers leave at zero. One inode counts its flushes. Another has the mask and state of the old DMAPI interface, as IRIX left them. The third is a version 1 inode, whose link count is a 16-bit field that later versions use for something else.

A reader should ignore the DMAPI fields and the flush counter. It gets the version 1 inode wrong when it reads the 32-bit link count, which is 0 here.

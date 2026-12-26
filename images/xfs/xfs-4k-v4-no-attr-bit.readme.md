# xfs-4k-v4-no-attr-bit

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

A version 4 volume whose superblock says that no file has attributes, although one has. Linux goes by the inode and shows the attribute; a reader that goes by the superblock loses it.

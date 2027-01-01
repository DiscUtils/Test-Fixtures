# xfs-val-super-031

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

A version 4 superblock without ATTRBIT (0x0010 of sb_versionnum), while a file has the attribute user.one.

A reader that looks for attributes only where the superblock has the bit shows the file without user.one.

Linux mounts without a word and returns user.one with its value; xfs_repair changes nothing.

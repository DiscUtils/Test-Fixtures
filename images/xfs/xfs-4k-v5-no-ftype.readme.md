# xfs-4k-v5-no-ftype

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, lazysbcount, projid32; an internal log of 16384 blocks, clean.

A version 5 volume without the file type feature, which only an unreleased mkfs.xfs of 2013 makes, written by Linux 7.3. Folder entries in the short, block and leaf form have no type byte.

A reader that expects the byte on every version 5 volume gets wrong names and inode numbers. The type of an entry is known from its inode only.

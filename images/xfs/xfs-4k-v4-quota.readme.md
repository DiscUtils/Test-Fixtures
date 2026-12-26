# xfs-4k-v4-quota

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

Version 4 project quota alone. The project file sits in the superblock field that otherwise names the group file, and the flags use the version 4 bits.

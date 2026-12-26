# xfs-4k-v4-quota-group-only

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

Group quota alone on a version 4 volume. The superblock names one file for groups or projects, and the flags say which of the two it is.

A reader that reads the flags as in version 5, or that looks in the users' file, finds nothing about group 1000.

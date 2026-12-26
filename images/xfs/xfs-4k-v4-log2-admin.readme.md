# xfs-4k-v4-log2-admin

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features none; an internal log of 16384 blocks, clean.

A version 4 volume that xfs_admin moved to version 2 of the log, with no mount since. The superblock says version 2 while the log still holds records of version 1. A reader has to go by the version in each record.

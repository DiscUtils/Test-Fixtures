# xfs-4k-v4-edit-sb-fixed

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The quota bit is set with no quota inodes. A reader must not require them. xfs_repair turns quotas off.

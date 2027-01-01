# xfs-val-super-006

**Facts** (generated from the build log and the tally): a 600 MiB image; XFS version 4 with 4096-byte blocks, 4096-byte sectors, 256-byte inodes, 8 allocation groups; features attr2, ftype; an internal log of 16384 blocks, clean.

A version 4 volume with 4096-byte sectors, stripe alignment, 16-bit project ids and file types in directory entries. A reader that assumes 512-byte sectors does not find the AG headers. One that ignores the type byte misreads the directory. One file has a project id.

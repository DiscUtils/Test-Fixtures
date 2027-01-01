# xfs-val-inode-031

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, lazysbcount, projid32; an internal log of 16384 blocks, clean.

Past form: a version 5 volume whose inodes have a flush counter other than 0 in bytes 30 and 31, as Linux 3.10 wrote them; today these bytes belong to the 64-bit extent count or have to be 0.

A reader that takes bytes 24 to 31 for the extent count although the inode has no NREXT64 flag finds no sound map, or one that wants zeros there refuses the root folder, and with it the volume.

Linux 3.10 and 5.17 mount it and return every name and file; Linux 5.19 and later refuse it, since they want bytes 24 to 31 to be 0.

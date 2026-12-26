# xfs-4k-xfsprogs-1-3-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features none; an internal log of 2048 blocks, clean.

The first form of version 4, from the oldest tools the corpus has: the flag for unwritten extents is off, so every mapped block holds data, whatever the top bit of its extent record would say later.

Linux of today refuses such a volume at the mount, and `xfs_repair` stops too. A reader that wants to open old disks can still read it.

# xfs-val-extent-027

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features none; an internal log of 2048 blocks, clean.

Past form: a version 4 volume without the bit for unwritten extents (EXTFLGBIT 0x1000 of sb_versionnum), the default of mkfs.xfs 1.1.0 to 1.3.0: no extent record carries that state.

A reader that takes such a volume for one it cannot read refuses it, as Linux 7.3 does; right are the 12000 bytes of /cases/XFS-BMAP-080/subject.

Linux 2.6.12 mounts it and returns the file; Linux 7.3 refuses the mount (EXTFLGBIT clear), xfs_repair 7.3.0 the superblock.

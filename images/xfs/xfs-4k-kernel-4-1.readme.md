# xfs-4k-kernel-4-1

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, finobt, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

An attribute value too large for the inode's attribute blocks, as Linux 4.1 wrote it. On a version 5 volume each block of such a value has a header, and one field of it is a log sequence number. Later kernels store all ones there; this one stored whatever the memory held.

A reader that takes the field for a real sequence number, or demands the fixed value, rejects a sound attribute.

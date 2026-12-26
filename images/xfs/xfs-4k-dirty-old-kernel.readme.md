# xfs-4k-dirty-old-kernel

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, lazysbcount, projid32; an internal log of 16384 blocks, dirty.

A dirty version 5 log as Linux 3.10 wrote it: a new inode chunk logged as buffers of type inode, with no inode create item. Its transaction headers include a type that kernels of today do not write.

Linux 3.10 wrote it. Its UUID differs from build to build, for the old `mkfs.xfs` cannot be told one.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.

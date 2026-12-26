# xfs-4k-kernel-3-10

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, lazysbcount, projid32; an internal log of 16384 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INODE-085: xfs:sb.version=5 & xfs:inode.v3_flushiter>0 & !xfs:inode.internal. The mistake it shows: opens the volume but takes the flush counter at offset 24 of a version 3 inode as the 64-bit extent count although the NREXT64 flag is clear, or leaves out objects or returns wrong bytes without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Each allocation group keeps a short ring of free blocks in reserve. On a 64-bit machine Linux 3.10 counted 118 places in a sector of 512 bytes; every other kernel counts 119. In the first group the ring has gone round: it starts at place 116 and ends at place 1. By today's count one unused place lies inside it, and `xfs_repair` finds a block number there that is no block.

A reader of files needs none of this. A writer that takes the ring as it stands would use that place as a free block.

Linux 3.10 raises a flush counter in every inode it writes, in two bytes that later kernels want to be zero in a version 5 inode. Linux 7.3 therefore refuses this volume at its root directory. The bytes are left as the writer wrote them. A reader that does not check them can read everything here.

# xfs-4k-rtgroups-count

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 8589934589 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-RT-071: xfs:sb.incompat.metadir & xfs:sb.rgcount=4294967295. The mistake it shows: a reader loads realtime groups that do not exist, allocates memory for four billion groups, or opens the volume and then loses or changes files that lie wholly on the data device. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A field edit of the primary superblock: the group count is the largest 32-bit value, and the realtime sizes agree with it. The device is far smaller, so the kernel refuses the mount ("cannot read last RT device sector"). The backup superblocks are unchanged.

# xfs-4k-edit-quota-v4bits-project

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-QUOTA-079: xfs:sb.version=5 & xfs:sb.qflags=56 & xfs:quota.project.inode>0. The mistake it shows: accepts the v4 quota bits on a v5 volume and then loses or changes a file because of them. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A v5 superblock with the v4 quota flags and the quota inode in the group field. The current driver refuses the volume, so its files cannot be read through it.

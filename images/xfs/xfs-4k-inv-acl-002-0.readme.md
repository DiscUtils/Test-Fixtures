# xfs-4k-inv-acl-002-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

An access list has an entry of an unknown kind. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-ACL-002/f`), byte 403 (byte 67987 of the image), 4 bytes: `00000099`, was `00000002`.

Linux 7.3 mounts, and an access fails: reading the attribute `system.posix_acl_access` of `/cases/XFS-INV-ACL-002/f` fails (EINVAL). `xfs_repair` finds it, and its repair throws data away.

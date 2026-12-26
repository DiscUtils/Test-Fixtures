# xfs-4k-inv-acl-001-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: An ACL attribute value (SGI_ACL_FILE or SGI_ACL_DEFAULT) is at least 4 bytes long, its length equals 4 + 12*acl_cnt, and acl_cnt is at most 25 on a v4 superblock or (65536-4)/12 = 5461 on a v5 superblock. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-ACL-001/f`), byte 387 (byte 67971 of the image), 4 bytes: `00000006`, was `00000005`. Inode 132 (`/cases/XFS-INV-ACL-001/f`), byte 451 (byte 68035 of the image), 12 bytes: `000000020000109200070000`, was `000000000000000000000000`.

Linux 7.3 mounts, and an access fails: reading the attribute `system.posix_acl_access` of `/cases/XFS-INV-ACL-001/f` fails (EUCLEAN). The kernel says: `Internal error xfs_acl_from_disk at line 50 of file fs/xfs/xfs_acl.c`. `xfs_repair` finds it, and its repair throws data away.

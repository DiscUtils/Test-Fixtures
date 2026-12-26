# xfs-4k-inv-inode-049-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 4096 blocks, clean.

The volume breaks this rule: A directory's data-fork extent count does not exceed the directory geometry maximum (m_dir_geo->max_extents). The rest of the volume is sound.

The break: Inode 524416 (`/cases/XFS-INV-INODE-049/d`), byte 76 (byte 78676044 of the image), 4 bytes: `7fffffff`, was `00000001`. Inode 524416 (`/cases/XFS-INV-INODE-049/d`), byte 64 (byte 78676032 of the image), 8 bytes: `000000007fffffff`, was `0000000000000001`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-INODE-049/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x80080 dinode`. `xfs_repair` finds it, and its repair throws data away.

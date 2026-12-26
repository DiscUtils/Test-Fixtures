# xfs-4k-inv-inv-dir-023-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: A directory inode has di_format local, extents or btree (never dev or uuid), and a local data fork holds di_size bytes that fit the literal area. The rest of the volume is sound.

The break: Inode 524416 (`/cases/XFS-INV-INV-DIR-023/d`), byte 5 (byte 78675973 of the image), 1 byte: `00`, was `02`.

Linux 7.3 mounts, and an access fails: listing and `lstat` of `/cases/XFS-INV-INV-DIR-023/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x80080 dinode`. `xfs_repair` finds it, and its repair throws data away.

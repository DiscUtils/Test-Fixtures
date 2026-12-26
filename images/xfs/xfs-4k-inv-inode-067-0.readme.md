# xfs-4k-inv-inode-067-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-INODE-067: Inode 128, byte 2 (byte 65538 of the image), 2 bytes: `81ed`, was `41ed`. The mistake it shows: [without inode.root] does not make this check: / has the type 'file' for 'dir', and the content '7aeadcc4c33e355e3129fe1e' for 'None'; /aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa00 is missing (314 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The inode named by sb_rootino is a directory. The rest of the volume is sound.

The break: Inode 128, byte 2 (byte 65538 of the image), 2 bytes: `81ed`, was `41ed`.

Linux 7.3 refuses the volume. The kernel says: `Internal error !S_ISDIR(VFS_I(rip)->i_mode) at line 1081 of file fs/xfs/xfs_mount.c`.

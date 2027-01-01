# xfs-chk-inode-028

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The file /cases/XFS-CHK-INODE-028/f has file type bits 0030000 in di_mode, which name no type; the inode's checksum is right. It is XFS-INV-INODE-004 break 0 again, built anew from its design after it had been merged into XFS-CHK-INODE-016, the inode version, which is another check.

The break: Inode 132 (`/cases/XFS-CHK-INODE-028/f`), byte 2 (byte 67586 of the image), 2 bytes: `31a4`, was `81a4`.

Linux 7.3 lists f in its folder and fails it when it is opened (xfs_dinode_verify, `Metadata corruption detected`); xfs_repair reports `bad inode type 030000` and clears the inode.

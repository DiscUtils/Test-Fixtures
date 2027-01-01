# xfs-chk-inode-029

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The file /cases/XFS-CHK-INODE-029/f has an attribute fork (user.big, one extent) whose format byte di_aformat says 4, UUID, a format that no fork uses; the inode's checksum is right. It is XFS-INV-BMAP-009 break 0 again, built anew from its design after it had been merged into XFS-CHK-INODE-016, the inode version, which is another check. The same check on the data fork (XFS-INV-INV-DIR-023, a directory with format DEV) went into this case.

The break: Inode 132 (`/cases/XFS-CHK-INODE-029/f`), byte 83 (byte 67667 of the image), 1 byte: `04`, was `02`.

Linux 7.3 lists f in its folder and fails it when it is opened (xfs_dinode_verify_fork, `Metadata corruption detected`); xfs_repair reports `illegal attribute format 4, ino 132` and rebuilds the attribute fork.

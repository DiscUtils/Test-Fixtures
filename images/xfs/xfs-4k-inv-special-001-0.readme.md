# xfs-4k-inv-special-001-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: The file-type bits (S_IFMT, 0xF000) of di_mode of a non-free inode are one of the seven defined types (0x1000 FIFO, 0x2000 CHR, 0x4000 DIR, 0x6000 BLK, 0x8000 REG, 0xA000 LNK, 0xC000 SOCK); a non-zero di_mode with file-type bits 0 or any other value is invalid. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-SPECIAL-001/chr`), byte 2 (byte 67586 of the image), 2 bytes: `31a4`, was `21a4`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-SPECIAL-001/chr` fails (EUCLEAN). The kernel says: `Metadata corruption detected at xfs_dinode_verify.part.0, inode 0x84 dinode`. `xfs_repair` finds it, and its repair throws data away.

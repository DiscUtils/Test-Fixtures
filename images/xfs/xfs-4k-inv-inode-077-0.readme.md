# xfs-4k-inv-inode-077-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: An unwritten extent (record flag bit 63 set) appears only in the data fork of a regular file, never in an attribute fork and never in a directory, symlink or other non-regular inode. The rest of the volume is sound.

The break: Inode 262272 (`/cases/XFS-INV-INODE-077/d`), byte 176 (byte 78708912 of the image), 1 byte: `80`, was `00`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it, and its repair throws data away.

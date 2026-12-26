# xfs-4k-inv-inv-dir-063-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: The di_size of a directory in leaf or node form is a whole number of directory blocks (it counts the data space only) and never exceeds XFS_DIR2_LEAF_OFFSET. The rest of the volume is sound.

The break: Inode 524416 (`/cases/XFS-INV-INV-DIR-063/d`), byte 56 (byte 78676024 of the image), 8 bytes: `0000000000000fff`, was `0000000000002000`.

Linux 7.3 mounts and reports nothing. `xfs_repair` changes nothing.

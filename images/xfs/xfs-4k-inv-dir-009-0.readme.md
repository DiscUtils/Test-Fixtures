# xfs-4k-inv-dir-009-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: The magic in the header of a v5 directory block is the one for its form: XDB3 (0x58444233) in a block-form directory block, XDD3 (0x58444433) in a data block of a leaf or node directory. The rest of the volume is sound.

The break: Folder block 0, byte 0 (byte 78704640 of the image), 4 bytes: `58444433`, was `58444233`.

Linux 7.3 mounts, and an access fails: listing of `/cases/XFS-INV-DIR-009/d` fails (EUCLEAN). The kernel says: `Metadata corruption detected at __xfs_dir3_data_check, xfs_dir3_data block 0x25878`. `xfs_repair` finds it, and its repair throws data away.

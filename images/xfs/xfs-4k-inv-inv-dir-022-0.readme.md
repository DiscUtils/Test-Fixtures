# xfs-4k-inv-inv-dir-022-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: On a v5 filesystem every da node, leaf and free block of a directory carries a CRC32C over the block that matches, a blkno equal to its own disk address, the filesystem uuid, and an owner equal to the directory's inode number. The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 32782, byte 0 (byte 78700544 of the image), 4096 bytes: the hash tree's root of `/cases/XFS-INV-INV-DIR-022/e`, with the place of its own in byte 16. The hash or attribute block at filesystem block 32782, byte 16 (byte 78700560 of the image), 8 bytes: `0000000000025870`, was `000000000006b070`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-INV-DIR-022/d/file000` fails (EUCLEAN), as do 519 more objects. The kernel says: `Metadata corruption detected at xfs_da3_node_lookup_int, xfs_da3_node block 0x25870`. `xfs_repair` finds it and repairs it without a loss.

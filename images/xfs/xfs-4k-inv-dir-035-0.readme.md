# xfs-4k-inv-dir-035-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: In a leaf or node directory the hashval of each leaf entry equals xfs_dir2_hashname of the name of the data entry its address names. The rest of the volume is sound.

The break: Dir data block, byte 1161 (byte 78697609 of the image), 1 byte: `58`, was `6e`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-DIR-035/d/Xnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn...` fails (ENOENT).

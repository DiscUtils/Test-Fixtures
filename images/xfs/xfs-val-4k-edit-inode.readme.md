# xfs-val-4k-edit-inode

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Inode fields and one extent at the edge of what they can hold, all of which `xfs_repair` passes. A file's only extent lies at the last file block that an extent record can name, far behind the end of the file, so the file reads as zeros. The file is 16 TiB long, so that a block number cut to 32 bits lies inside it. Three files have the first and the last modification time of the 64-bit format, and 1970. One file has the highest generation and change counter. A file belongs to user and group 4294967295, numbers that no program can set, and a symlink has the setuid, setgid and sticky bits. A file and a directory have every flag set that does not need a realtime device.

A reader gets these wrong when it multiplies the block number by the block size in 64 bits, reads the times with a sign, or refuses a flag it does not know.

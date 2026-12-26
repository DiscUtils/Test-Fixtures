# xfs-4k-inv-attr-014-2

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

An attribute of one file says that its value is almost 4 GiB long, while the value has two blocks. No value may be longer than 64 KiB. A reader that asks for memory by this number fails or gets far too much; one that takes the number as signed sees a negative length.

The break: The hash or attribute block at filesystem block 15, byte 4072 (byte 65512 of the image), 4 bytes: `fffffff0`, was `00001f40`.

Linux 7.3 does not end: reading the attribute `user.a` of `/cases/XFS-INV-ATTR-014/f` fails (HANGS). `xfs_repair` changes nothing.

Linux gets this wrong itself: a program that asks for the value never gets an answer, and xfs_repair says nothing. Don't read the attribute with a kernel that has to stay up. A right reader refuses the length. The rest of the volume is sound.

# xfs-4k-inv-attr-010-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The volume breaks this rule: A shortform attribute fork is walked exactly by its header: hdr.count entries, each with a nonzero namelen, whose end falls inside hdr.totsize, and the last entry ends at hdr.totsize, which does not exceed the literal area of the attr fork. The rest of the volume is sound.

The break: Inode 128, byte 503 (byte 66039 of the image), 6 bytes: `010200674d4b`, was `000000000000`. Inode 128, byte 474 (byte 66010 of the image), 1 byte: `03`, was `02`.

Linux 7.3 refuses the volume. The kernel says: `Metadata corruption detected at xfs_attr_shortform_verify, inode 0x80 attr fork`. `xfs_repair` finds it and repairs it without a loss.

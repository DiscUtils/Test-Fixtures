# xfs-4k-inv-dir-003-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The volume breaks this rule: Each entry of a da interior node holds as hashval the greatest hash value stored in the child block it points to (its last LEAFN hash, or last entry of the child node). The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 32781, byte 16 (byte 78696464 of the image), 4 bytes: `06c09ab1`, was `06c09ab2`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-DIR-003/d/f0000161` fails (ENOENT). `xfs_repair` finds it and repairs it without a loss.

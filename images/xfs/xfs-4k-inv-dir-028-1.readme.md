# xfs-4k-inv-dir-028-1

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: A directory has exactly one '.' entry and one '..' entry: no other entry carries the name '.' or '..'. The rest of the volume is sound.

The break: Folder block 0, byte 105 (byte 78704745 of the image), 2 bytes: `2e2e`, was `6162`. Folder block 0, byte 3920 (byte 78708560 of the image), 4 bytes: `0000172e`, was `000030e2`.

Linux 7.3 mounts and reports nothing. The changed entry is a folder with a file; a listing by the kernel has `..` twice, and programs skip both. `xfs_repair` finds it and moves the folder to `lost+found`.

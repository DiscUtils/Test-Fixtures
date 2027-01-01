# xfs-val-4k-dirblk

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Directory blocks of 8192 bytes on 4096-byte file system blocks: two folders in block form filled past the first file system block, a folder in node form with a free block, and a plain file. A reader that treats a directory block as one file system block loses entries or fails the checksum.

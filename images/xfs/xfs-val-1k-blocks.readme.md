# xfs-val-1k-blocks

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 1024-byte blocks, 1024-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 65536 blocks, clean.

Blocks and sectors of 1 KiB, user quota on. Remote attribute values that fill their blocks exactly and that spill one byte over; a remote symlink in one extent of two blocks, with one header and the text running on into the second block; two remote symlinks in two separate one-block extents, each block with its own header. A reader can go wrong by expecting a header per block, one header per target, or adjacent blocks.

# xfs-val-4k-ci

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Version 5 volume with ASCII case-insensitive names. Folders in short, block, leaf and node form hold mixed-case names, some with accented letters stored as UTF-8. One file has many hard links whose names differ from their folded form. The names are stored as written, but the hashes are computed from the folded bytes, which includes bytes above 0x7f, not only A to Z. A reader that hashes the stored bytes, or folds ASCII only, lists the names but cannot look some of them up.

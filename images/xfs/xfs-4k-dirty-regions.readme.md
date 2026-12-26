# xfs-4k-dirty-regions

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

One checkpoint in the log changes every second entry of a folder with blocks of 64 KiB, so that one buffer in the log has 257 pieces, and it goes on over several log records. In `/cases/XFS-LOG-054/subject` were 511 long names; the log removes 255 of them and adds 600 files in `many`. A replay that stops after the first record, or that leaves out pieces, shows names that are gone or lacks new ones.

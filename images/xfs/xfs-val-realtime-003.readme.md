# xfs-val-realtime-003

**Facts** (generated from the build log and the tally): a 1500 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 16384 blocks.

The largest realtime group size there is, on a realtime section of a few megabytes: a group's bitmap is sized by the group and not by the section, so its file takes more than 250 MiB of the data section. A reader that maps the whole bitmap, or computes sizes in 32 bits, fails here. The data section is large only to leave room for that file.

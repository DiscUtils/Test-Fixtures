# xfs-4k-log-append-rmt

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The value of one extended attribute is 3500 bytes long and lies in a block of its own. The log holds a change to the start of that block: 72 bytes of the value. The record was written by an edit, as no driver logs these blocks.

Replay copies the bytes into the block and computes its checksum again. The block's own log sequence number stays at `none`, as such blocks never carry one. A reader that skips the item, or that does not renew the checksum, shows the old value or an error.

# xfs-4k-log-append-uuid

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A real driver crash after writing a file; then the AGF on disk got a foreign UUID and the LSN of the very record that logs it. Recovery applies the buffer anyway and restores the block. A replayer that compares only LSNs skips it and keeps the foreign UUID. Without recovery the volume cannot be mounted.

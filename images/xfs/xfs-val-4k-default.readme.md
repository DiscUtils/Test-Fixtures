# xfs-val-4k-default

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The base fixture: what a reader meets on a volume made today with no option chosen, by the current mkfs.xfs and Linux driver. Every
other XFS fixture differs from this one in the setting or state its name says. It has one folder per ordinary form of files, extent
maps, attributes, ACLs, directories, links, special files, inode flags and shared extents, so a reader that passes it handles the
everyday volume; past formats, other block sizes, realtime devices, quotas and dirty logs are in fixtures of their own.

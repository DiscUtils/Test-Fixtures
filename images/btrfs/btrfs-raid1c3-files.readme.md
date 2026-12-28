# btrfs-raid1c3-files

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID1C3 for data and RAID1C4 for metadata on four devices. What a careless reader does with it: Does not know the two profile bits: the chunks are refused, or read as single from a wrong place. Right: 1000 bytes in the leaf, 1 MiB and 100 KiB, each line with its own offset.

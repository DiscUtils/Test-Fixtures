# btrfs-raid10-files

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID10 on four devices: two pairs. What a careless reader does with it: Goes over all four stripes in turn, or pairs stripe 0 with 2: wrong bytes behind the first 64 KiB. Right: 1000 bytes in the leaf, 1 MiB and 100 KiB, each line with its own offset.

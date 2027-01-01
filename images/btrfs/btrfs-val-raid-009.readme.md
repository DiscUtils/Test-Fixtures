# btrfs-val-raid-009

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID5 for data and metadata on three devices. What a careless reader does with it: Counts the parity as data, or does not turn it with the rows: wrong bytes from the second full stripe on. Right: 1 MiB, each line with its own offset.

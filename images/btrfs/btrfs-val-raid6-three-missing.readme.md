# btrfs-val-raid6-three-missing

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID6 of three devices with one of them left. What a careless reader does with it: Runs its sum over the data columns to an index below 0 where there is one data column: a crash or wrong bytes. Right: every file.

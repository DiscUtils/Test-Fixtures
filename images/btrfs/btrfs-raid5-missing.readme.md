# btrfs-raid5-missing

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID5 of three devices without the first. What a careless reader does with it: Returns zeros or an error for what lay on the missing device. Right: every file, rebuilt from the other data and the parity.

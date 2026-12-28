# btrfs-raid10-missing

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID10 without devices 1 and 4: one of each pair. What a careless reader does with it: Allows one missing device and refuses the volume, or reads from the missing half. Right: every file.

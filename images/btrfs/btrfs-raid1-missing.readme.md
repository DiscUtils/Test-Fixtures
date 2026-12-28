# btrfs-raid1-missing

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID1 without its first device, which has the first copy of everything. What a careless reader does with it: Reads the first copy, which is not there, or asks for all devices. Right: every file.

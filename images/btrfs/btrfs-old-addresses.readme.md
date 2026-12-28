# btrfs-old-addresses

**Facts** (generated from the build log and the tally): a 1 GiB image.

A volume of btrfs-progs 4.14, whose first chunk lies at byte 0 of the device. What a careless reader does with it: Takes a stripe at byte 0, or in the first MiB, for an unused or broken one: the system chunk is not mapped. Right: every file.

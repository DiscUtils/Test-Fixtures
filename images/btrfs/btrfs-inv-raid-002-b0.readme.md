# btrfs-inv-raid-002-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

This does not hold here: A tree block in a striped chunk (RAID0, RAID10, RAID5, RAID6) lies inside one 64 KiB stripe unit. What a careless reader does with it: Maps the first byte of the block and reads the rest from the same device: its checksum fails. Right: half of the root of tree 5 lies on each device, and all files read.

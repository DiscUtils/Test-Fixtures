# btrfs-raid5-two

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID5 with one data stripe. What a careless reader does with it: Asks for three stripes and refuses the volume. Right: 1000 bytes in the leaf, 1 MiB and 100 KiB, each line with its own offset.

# btrfs-inv-raid-001-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

This does not hold here: A RAID10 chunk's num_stripes is a multiple of sub_stripes (2). What a careless reader does with it: Makes two pairs of three stripes: the second 64 KiB of big come from the third device. Right: one pair, and a stripe that nothing uses: big reads whole.

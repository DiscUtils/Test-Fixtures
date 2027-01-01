# btrfs-val-raid-011

**Facts** (generated from the build log and the tally): a 512 MiB image.

RAID5 chunks of four stripes, and of three where the smallest device was full. What a careless reader does with it: Takes the stripe count from the number of devices, or from the first chunk: `later` is wrong. Right: each chunk has its own.

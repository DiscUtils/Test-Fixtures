# btrfs-val-raid-006

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID1 over three devices, whose chunks lie on different pairs. What a careless reader does with it: Takes stripe n for device n: another device, wrong bytes. Right: each chunk names its own two devices.

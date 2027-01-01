# btrfs-val-raid-001

**Facts** (generated from the build log and the tally): a 256 MiB image.

Single chunks that lie on two devices. What a careless reader does with it: Reads every chunk from one device: `big` or `sub` is wrong. Right: each from the device that its chunk's stripe names.

# btrfs-val-device-011

**Facts** (generated from the build log and the tally): a 256 MiB image.

A volume that grew on a seed: the first disk is the new device, the second the seed. What a careless reader does with it: Asks for the volume's own fsid in every device item, disk and tree block: the seed is not found, and `big` with it. Right: the old files from the seed, `new` from the first disk.

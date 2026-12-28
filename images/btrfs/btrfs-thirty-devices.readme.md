# btrfs-thirty-devices

**Facts** (generated from the build log and the tally): a 128 MiB image.

Thirty devices: their items and the chunks fill more than one leaf. What a careless reader does with it: Takes the chunk tree's root for a leaf, or reads one leaf: later chunks are not found. Right: every file.

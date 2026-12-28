# btrfs-inv-subvol-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The size of a UUID tree item (type 251 or 252) is a multiple of 8, an array of 8-byte subvolume ids. What a careless reader does with it: Reads 8 bytes of an item of 7 and takes a subvolume id out of two items. Right: a listing never needs the tree, and all is there.

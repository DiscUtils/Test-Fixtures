# btrfs-inv-file-009-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: num_bytes of a regular or preallocated file extent item is not 0. What a careless reader does with it: Goes on by 0 bytes without end. Right: Linux steps over the item, and its range is zeros.

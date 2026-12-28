# btrfs-inv-symlink-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The file extent item of a symlink is an inline extent, not a regular or preallocated one. What a careless reader does with it: Takes the bytes behind the header for the target and returns an address and lengths as text. Right: an error for the target.

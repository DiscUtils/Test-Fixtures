# btrfs-inv-comp-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A preallocated file extent item has compression 0. What a careless reader does with it: Asks for the type first and returns zeros. Right: an error for f, as Linux takes the range for a stream.

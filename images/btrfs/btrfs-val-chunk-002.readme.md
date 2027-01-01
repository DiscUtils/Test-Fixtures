# btrfs-val-chunk-002

**Facts** (generated from the build log and the tally): a 256 MiB image.

The first of two devices, whose super block maps two system chunks of different length. What a careless reader does with it: Reads the first entry of the array alone, or takes one length for all: the chunk tree's root is in no chunk. Right: 2 stripes, then 1.

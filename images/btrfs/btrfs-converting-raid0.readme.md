# btrfs-converting-raid0

**Facts** (generated from the build log and the tally): a 512 MiB image.

Data chunks of two profiles at once, as a conversion leaves them that was stopped after one chunk. What a careless reader does with it: Takes one profile for all data chunks: `b` is read as single and is wrong behind its first 64 KiB. Right: each chunk by its own type.

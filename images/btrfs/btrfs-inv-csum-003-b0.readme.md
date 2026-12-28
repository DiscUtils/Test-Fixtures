# btrfs-inv-csum-003-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: Every sector of a regular (not preallocated, not hole) extent referenced by a file without NODATASUM has an entry in the checksum tree. What a careless reader does with it: Takes a sector without an entry for one that needs none: the first 4 KiB of data.bin are those of offset 8192. Right: an error for them, the rest reads.

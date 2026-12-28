# btrfs-inv-comp-003-b1

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The LE32 lengths of an LZO extent stay in bounds: in a regular extent the total is at most disk_num_bytes and 128 KiB and, rounded up to a sector, not below disk_num_bytes, each segment length is at most the LZO worst case for a sector (4421 bytes at 4 KiB) and the segment ends within disk_num_bytes; in an inline extent the total is the item size less 21 and the one segment length is the total less 8. What a careless reader does with it: Goes to the next segment by the length and reads it out of the middle of another, or overruns a buffer. Right: an error for f.

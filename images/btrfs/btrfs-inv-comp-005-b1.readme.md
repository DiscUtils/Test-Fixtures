# btrfs-inv-comp-005-b1

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A compressed extent holds a stream its decoder accepts: valid zlib data, a zstd frame (writers make windows of at most 128 KiB; the exact window limit of the reader is not known, v7.3 read 256 KiB without an error and refused 8 MiB), or LZO segments that are valid LZO1X. What a careless reader does with it: Copies from before the start of its output, bytes of something else, or an error that nobody can place. Right: an error for f.

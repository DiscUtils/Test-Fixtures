# exfat-inv-dir-004-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A directory's DataLength is at most 256 MB (268435456 bytes). What a careless reader does with it: allocates a buffer of DataLength bytes and fails with out of memory.

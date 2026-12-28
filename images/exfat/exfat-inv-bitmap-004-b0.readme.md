# exfat-inv-bitmap-004-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: Every cluster a file, the up-case table or the root directory occupies has its bit set in the allocation bitmap. What a careless reader does with it: treats a clear bit as unallocated and returns zeros or an error in place of the file content.

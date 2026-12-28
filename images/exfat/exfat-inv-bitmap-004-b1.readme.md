# exfat-inv-bitmap-004-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: Every cluster a file, the up-case table or the root directory occupies has its bit set in the allocation bitmap. What a careless reader does with it: tests the bit of the root directory's cluster before it reads the directory, and refuses the volume or lists nothing.

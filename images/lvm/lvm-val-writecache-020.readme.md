# lvm-val-writecache-020

**Facts** (generated from the build log and the tally): a 64 MiB image.

A writecache whose superblock seq_count is just above 2^63 while its one committed entry is 2^63-1: the kernel compares unsigned and reads the cache block, a reader that compares signed or by the low 32 bits reads the origin. It replaces the near-2^64 pair of lvm-val-layers-edited-1, where both compares agreed.

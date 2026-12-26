# lvm-inv-cache-003

**Facts** (generated from the build log and the tally): a 128 MiB image.

Takes the cache superblock without its checksum: with one cache block instead of all, older bytes of the origin come out for the rest. The driver refuses the cache.

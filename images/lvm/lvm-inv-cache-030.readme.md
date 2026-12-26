# lvm-inv-cache-030

**Facts** (generated from the build log and the tally): a 128 MiB image.

Skips a mapping of a block past the end of the origin, and reads a block that is newer in the cache from the origin: older bytes. The driver refuses the cache, as cache_check finds the mapping.

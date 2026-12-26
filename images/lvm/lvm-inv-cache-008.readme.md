# lvm-inv-cache-008

**Facts** (generated from the build log and the tally): a 128 MiB image.

Lets one of the two cache blocks for origin block 1 win: the volume is read, with either block's bytes at 64 KiB. The driver refuses the cache, as cache_check finds the second entry.

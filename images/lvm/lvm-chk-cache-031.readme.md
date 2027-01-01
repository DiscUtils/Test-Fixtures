# lvm-chk-cache-031

**Facts** (generated from the build log and the tally): a 128 MiB image.

Takes version 0 for 1, whose dirty flags stand in the mapping and not in a bitset: every cached block looks clean, and the older bytes of the origin come out. The driver refuses the cache.

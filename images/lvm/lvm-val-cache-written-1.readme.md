# lvm-val-cache-written-1

**Facts** (generated from the build log and the tally): a 500 MiB image.

Both versions of the cache metadata, clean and dirty. Version 1 keeps the dirty flag in the mapping array and version 2 in a bitset of its own, so a reader that knows only one of them returns stale blocks. The bitset sizes lie around one 64-bit word.

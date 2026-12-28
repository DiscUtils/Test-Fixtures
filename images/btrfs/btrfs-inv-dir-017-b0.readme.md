# btrfs-inv-dir-017-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A DIR_ITEM or DIR_INDEX item is not empty: it holds at least one record. What a careless reader does with it: Reads an entry's header at the place of an item without bytes, finds the item beside it there and lists mango twice, or fails outside the block. Right: zebra, apple and mango once, or an error.

# btrfs-inv-dir-011-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A DIR_INDEX item holds exactly one record. What a careless reader does with it: Reads on in the item as in a DIR_ITEM and lists apple and mango from one index item. Right: Linux lists its first record only, zebra and apple; mango opens by its name.

# btrfs-inv-dir-010-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: In a subvolume tree every name has both a DIR_ITEM record and a DIR_INDEX item with the same location, type and name. What a careless reader does with it: Lists appla from the index and opens it by the number beside it. Right: appla gives an error, as a search by name finds only apple.

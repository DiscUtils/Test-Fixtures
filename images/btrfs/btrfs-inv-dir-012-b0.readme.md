# btrfs-inv-dir-012-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The key offset of a DIR_INDEX item is 2 or more. What a careless reader does with it: Lists zebra, whose index 1 stands for the entry `..`. Right: the listing begins at 2 and shows apple and mango; zebra opens by its name.

# btrfs-inv-dir-015-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: Only an inode whose mode is a directory has DIR_ITEM and DIR_INDEX items. What a careless reader does with it: Sees entries below d and lists it as a folder. Right: d is a file of 30 zero bytes.

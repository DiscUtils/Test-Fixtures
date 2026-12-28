# btrfs-inv-tree-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A tree block's header level is below 8 and equals the level that led to it: the root item's or super block's level for a root block, the parent's level minus 1 for a child. What a careless reader does with it: Reads the leaf's items as pointers and follows them. Right: an error for what lies in the leaf; the volume opens.

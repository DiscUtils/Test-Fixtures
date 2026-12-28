# btrfs-inv-tree-004-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The bytenr in a tree block's header equals the logical address the block is read from. What a careless reader does with it: Takes the block for the one that it asked for: a/f20 has the bytes of b/f20. Right: an error for what lies in the leaf.

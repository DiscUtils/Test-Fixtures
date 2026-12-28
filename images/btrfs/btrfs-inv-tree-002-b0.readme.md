# btrfs-inv-tree-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A tree block's header generation equals the generation in the key pointer, root item or super block that leads to it. What a careless reader does with it: Does not compare the generation: a/f20 has the bytes that it had before the last change. Right: an error for what lies in the leaf.

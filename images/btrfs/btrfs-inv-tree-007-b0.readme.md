# btrfs-inv-tree-007-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-TREE-007: root block of tree 5 nritems@96 u32 494. The mistake it shows: Reads pointers up to and over the end of the block. Right: refused.

This does not hold here: A node holds at least 1 and at most (nodesize - 101) / 33 key pointers (493 at nodesize 16384). What a careless reader does with it: Reads pointers up to and over the end of the block. Right: refused.

# btrfs-inv-tree-012-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: Every key in a tree block is below the key of the next key pointer in its parent, and so below every later key pointer of its ancestors. What a careless reader does with it: Trusts the order between leaves: what it finds by a search and what a walk shows are not the same, or a name comes twice. Right: all names are found, whatever the listing leaves out.

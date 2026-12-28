# btrfs-inv-tree-011-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-TREE-011: header of root item of tree 5 key.type@8 u8 133. The mistake it shows: Shows a volume without files. Right: refused.

This does not hold here: The root tree holds a ROOT_ITEM for the top-level file tree (objectid 5). What a careless reader does with it: Shows a volume without files. Right: refused.

# btrfs-inv-tree-008-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-TREE-008: header of dir index of path /d/bb key.offset@9 u64 2 ref of path /d/bb index@0 u64 2. The mistake it shows: Has two items for one key and finds one of them: bb is listed and not found, or not listed. Right: the leaf is refused, and with this root the volume.

This does not hold here: The keys of a tree block, leaf or node, are strictly ascending by (objectid, type, offset), each unsigned. What a careless reader does with it: Has two items for one key and finds one of them: bb is listed and not found, or not listed. Right: the leaf is refused, and with this root the volume.

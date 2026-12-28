# btrfs-inv-subvol-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SUBVOL-002: replace (256, 132, 0) of the root tree from root item of tree 256 @0:400. The mistake it shows: Reads the fixed 439 bytes, the last 39 of another item, and shows s as sound with times that are none. Right: refused.

This does not hold here: The size of a ROOT_ITEM is 439 bytes, or 239 bytes (the legacy item that ends before generation_v2). What a careless reader does with it: Reads the fixed 439 bytes, the last 39 of another item, and shows s as sound with times that are none. Right: refused.

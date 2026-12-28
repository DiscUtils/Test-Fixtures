# btrfs-inv-dir-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DIR-001: header of (*, 84, 0x5225aa39) of tree 5 offset@9 u64 0x5225aa3a. The mistake it shows: Finds names by reading every item and never compares the hash: lists and opens apple as sound. Right: refused, as the leaf also holds the top folder.

This does not hold here: The key offset of a DIR_ITEM equals crc32c (initial value 0xFFFFFFFE, no final XOR) of the name of every record in the item. What a careless reader does with it: Finds names by reading every item and never compares the hash: lists and opens apple as sound. Right: refused, as the leaf also holds the top folder.

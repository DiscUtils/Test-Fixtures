# btrfs-inv-link-005-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-LINK-005: extref of path /d/061xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx name_len@16 u16 256. The mistake it shows: Reads the name past the item, or into a buffer of 255 bytes. Right: refused.

This does not hold here: Each record of an INODE_EXTREF item has a name_len of 1 to 255 and lies, header and name, inside the item. What a careless reader does with it: Reads the name past the item, or into a buffer of 255 bytes. Right: refused.

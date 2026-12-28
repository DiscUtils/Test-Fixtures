# btrfs-inv-link-004-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-LINK-004: ref of path /d1/d2/d3/f name_len@8 u16 200. The mistake it shows: Reads the name past the item and calls the file by 200 bytes of the leaf. Right: refused.

This does not hold here: Each record of an INODE_REF item has a name_len of 1 to 255 and lies, header and name, inside the item. What a careless reader does with it: Reads the name past the item and calls the file by 200 bytes of the leaf. Right: refused.

# btrfs-inv-inode-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-INODE-002: replace (258, 1, 0) of tree 5 from inode of path /f @1:159. The mistake it shows: Reads 160 bytes whatever the item's size is: each field of f is made of bytes of its neighbour, and the last byte is another item's. Right: refused.

This does not hold here: The item of key (inode, INODE_ITEM, 0) is exactly 160 bytes long. What a careless reader does with it: Reads 160 bytes whatever the item's size is: each field of f is made of bytes of its neighbour, and the last byte is another item's. Right: refused.

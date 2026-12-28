# btrfs-inv-dir-016-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DIR-016: header of (262, 12, 259) of tree 5 objectid@0 u64 263. The mistake it shows: Never misses the inode of the reference and lists d as sound. Right: refused.

This does not hold here: In a subvolume tree every DIR_ITEM, DIR_INDEX, INODE_REF, INODE_EXTREF, XATTR_ITEM and EXTENT_DATA item belongs to an objectid that has an inode item, which precedes it in key order. What a careless reader does with it: Never misses the inode of the reference and lists d as sound. Right: refused.

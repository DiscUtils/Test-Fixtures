# btrfs-inv-link-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: In a subvolume tree every entry with an inode location has a matching INODE_REF or INODE_EXTREF record (same parent, name and index), and every reference record has a DIR_ITEM and DIR_INDEX entry in the parent it names; the reference named ".." by which a subvolume's top directory (inode 256) names itself has no entry. What a careless reader does with it: Builds the path of an inode from its reference and calls the file zebrb. Right: zebra, as the entries say.

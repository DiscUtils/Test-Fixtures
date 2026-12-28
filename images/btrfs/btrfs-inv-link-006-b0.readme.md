# btrfs-inv-link-006-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The parent named by an INODE_REF key offset or an extref's parent_objectid is in [256, -256] and is an existing directory inode of the same subvolume. What a careless reader does with it: Goes up from mango to a parent that is not there and loses the file or fails. Right: the entries lead to it.

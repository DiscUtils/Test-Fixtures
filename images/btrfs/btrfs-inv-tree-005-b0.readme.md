# btrfs-inv-tree-005-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The fsid in a tree block's header is the volume's metadata fsid (the fsid, or metadata_uuid when METADATA_UUID is set) or the fsid of one of its seed devices. What a careless reader does with it: Takes a block that another file system left: a/f20 has other bytes. Right: an error for what lies in the leaf.

# btrfs-inv-subvol-008-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The tree of a linked subvolume holds an inode item for the root_dirid of its root item (256). What a careless reader does with it: Shows s by the inode that its root item holds, or as an empty folder. Right: an error for s.

# btrfs-inv-subvol-006-b1

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: Following the ROOT_BACKREF items from any linked subvolume id reaches subvolume 5 without visiting an id twice, and following down from a subvolume the subvolume entries that have a matching ROOT_REF (parent, 156, child; same dirid and name) never leads back into a subvolume already on the path. What a careless reader does with it: Enters s1 again below itself, a/s1/b/s2/b/s2, without end. Right: an error for a/s1/b/s2.

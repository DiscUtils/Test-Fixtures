# btrfs-inv-subvol-007-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The `default` entry of root tree directory 6, when present, names a subvolume that has a ROOT_ITEM with refs above 0. What a careless reader does with it: Looks up the default subvolume first and does not open the volume. Right: a listing from the top level reads all.

# btrfs-dmg-super-001

**Facts** (generated from the build log and the tally): a 256 MiB image.

Two states of one volume: the primary super block names the older one, its copy at 64 MiB the newer. What a careless reader does with it: Takes the copy of the highest generation, or the last one that it finds, and shows b.txt. Right: the primary decides: a.txt.

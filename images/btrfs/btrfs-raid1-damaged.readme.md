# btrfs-raid1-damaged

**Facts** (generated from the build log and the tally): a 256 MiB image.

Damaged copies: the first sector of `big` in copy 1 and the second in copy 2, and the root blocks of the file tree and of the chunk tree. What a careless reader does with it: Reads one copy only, or changes to another for a whole extent and finds none that is good throughout. Right: every file, sector by sector from a good copy.

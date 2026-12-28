# btrfs-raid1c3-damaged

**Facts** (generated from the build log and the tally): a 256 MiB image.

Damaged copies: the first sector of `big` in copies 1 and 2 and the second in copy 3, and the root blocks of the file tree and of the chunk tree. What a careless reader does with it: Tries two copies and gives up, though the third is good. Right: every file, sector by sector from a good copy.

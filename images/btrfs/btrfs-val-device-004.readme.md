# btrfs-val-device-004

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID1 whose first device was away while the second was written, and is back with its older super block and tree blocks. What a careless reader does with it: Takes the first disk's super block, or its copy of a tree block, which is sound but of an older generation: `later` is missing and `big` is old. Right: the state of the second disk.

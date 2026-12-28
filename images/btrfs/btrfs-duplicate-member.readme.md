# btrfs-duplicate-member

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID1 with two disks for its second device: the current one and an older copy. What a careless reader does with it: Takes the disk that comes last, or any: `later` is missing or `big` is old where the older copy is read. Right: of two disks with one device number and UUID the one of the higher generation.

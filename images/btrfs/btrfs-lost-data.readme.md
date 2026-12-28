# btrfs-lost-data

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID1 for metadata and RAID0 for data, without the second device. What a careless reader does with it: Refuses the volume, or returns zeros for what is lost. Right: the names, `inline.txt`, and an error for every second 64 KiB of `big`.

# partitions-apm-map-entry-second

**Facts** (generated from the build log and the tally): a 64 MiB image.

The map's own entry (type Apple_partition_map) is not entry 1; a data partition's entry comes first (entries in any order, pdisk can reorder them). What a careless reader does with it: takes entry 1 to be the map: skips a data partition, refuses the disk or returns no partitions. On this image entry 1 is data1 (Apple_HFS, block count 16384): skipping it loses the 8 MiB partition, requiring type Apple_partition_map there (FreeBSD does, traces/other-readers.md) finds no map, and taking its block count as the map's size gives 16384.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.

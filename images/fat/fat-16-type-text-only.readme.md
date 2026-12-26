# fat-16-type-text-only

**Facts** (generated from the build log and the tally): a 4 MiB image.

A volume that calls itself FAT16 but has the clusters of FAT12, as mkdosfs 3.0.17 made it. What a careless reader does with it: takes the FAT type from the text in the boot sector.

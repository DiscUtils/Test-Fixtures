# fat-32-sector-4096

**Facts** (generated from the build log and the tally): a 320 MiB image.

FAT32 with sectors of 4096 bytes: FSInfo and the backup are counted in them. What a careless reader does with it: takes every sector for 512 bytes; looks for 55 AA in the last two bytes of the logical sector.

# fat-16-times-in-a-zone

**Facts** (generated from the build log and the tally): a 16 MiB image.

Times around the ends of a day, a leap day and the last year, on FAT16 read with time_offset=-330: the stored times are 5 h 30 min behind UTC. What a careless reader does with it: the driver adds the offset of the mount to every time, over the ends of day, month and year.

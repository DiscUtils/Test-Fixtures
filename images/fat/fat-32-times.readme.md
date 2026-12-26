# fat-32-times

**Facts** (generated from the build log and the tally): a 40 MiB image.

The date and time fields of an entry at their ends, past them and unset, on FAT32; read in UTC. What a careless reader does with it: gives no time for 1980-01-01 00:00:00, taking it for never set; gives no time for month 0 or day 0; reads six bits of the year.

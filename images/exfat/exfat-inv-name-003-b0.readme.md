# exfat-inv-name-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A File set holds at least NameLength / 15, rounded up, File Name entries directly after its Stream Extension. What a careless reader does with it: reads NameLength characters into the following entries or past the set and returns garbage or fails.

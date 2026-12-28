# exfat-inv-set-007-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: No directory entry has EntryType 80h. What a careless reader does with it: takes 80h as the end-of-directory marker and misses /keep2.txt, or fails the directory.

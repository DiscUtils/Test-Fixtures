# exfat-inv-dir-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: ValidDataLength of a directory's Stream Extension equals its DataLength. What a careless reader does with it: reads the directory as a file, gets zeros past ValidDataLength and lists only the files of the first cluster (f01..f42; f43 is cut after its Stream Extension).

# exfat-inv-file-001-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: ValidDataLength of a file's Stream Extension is at most its DataLength. What a careless reader does with it: compares the two lengths as signed numbers, so the huge value passes as not above DataLength and is used as a length.

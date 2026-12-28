# fat-inv-bpb-006-b0

**Facts** (generated from the build log and the tally): a 1440 KiB image.

The volume ends one sector before its data area begins. What a careless reader does with it: takes the number of clusters for a very large one where the data starts behind the volume's end, and with it the volume for FAT16.

# fat-inv-bpb-006-b0

**Facts** (generated from the build log and the tally): a 1440 KiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-006: set bpb+sectors16 32. The mistake it shows: takes the number of clusters for a very large one where the data starts behind the volume's end, and with it the volume for FAT16 (clusters-below-zero: a volume that is none, with 8 names in it).

The volume ends one sector before its data area begins. What a careless reader does with it: takes the number of clusters for a very large one where the data starts behind the volume's end, and with it the volume for FAT16.

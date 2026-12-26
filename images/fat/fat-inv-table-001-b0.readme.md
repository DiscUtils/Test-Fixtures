# fat-inv-table-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

The volume has more clusters than its FAT has entries. What a careless reader does with it: counts the clusters without a look at the room in the FAT; refuses a volume whose FAT is too short for its clusters.

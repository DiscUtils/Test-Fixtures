# ntfs-val-log-006

**Facts** (generated from the build log and the tally): an image.

A volume cut off after folder d's index blocks were updated, the folder was emptied and removed, and subject was written into the freed clusters (NTFS-VAL-LOG-006). The log holds DeleteDirtyClusters records for the 64 clusters that subject now occupies, 52 of them targets of logged updates. A replay that does not drop them writes old index blocks over subject. No wrong reader has been run against it.

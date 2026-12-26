# fat-inv-file-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

A file with a size and no first cluster: the driver gives zeros. What a careless reader does with it: takes a file without a first cluster as empty.

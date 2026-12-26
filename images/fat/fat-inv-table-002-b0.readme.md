# fat-inv-table-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT[0] holds the media byte with zeros above it. What a careless reader does with it: takes the volume only when FAT[0] holds the media byte with ones above it.

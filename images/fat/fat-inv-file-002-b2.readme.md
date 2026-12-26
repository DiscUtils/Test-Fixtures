# fat-inv-file-002-b2

**Facts** (generated from the build log and the tally): a 16 MiB image.

The first cluster of a file is 0xFFFF, an end mark. What a careless reader does with it: takes a first cluster in the range of the end marks for an empty file.

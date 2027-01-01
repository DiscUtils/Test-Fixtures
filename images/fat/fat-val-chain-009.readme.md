# fat-val-chain-009

**Facts** (generated from the build log and the tally): a 40 MiB image.

The values that a FAT entry can hold on FAT32: links forward and back, to the first and the last cluster, every end mark, a bad cluster. What a careless reader does with it: takes only the all-ones value as the end of a chain; takes every file and folder as clusters in a row; takes the last cluster for one outside the volume, numbering the clusters from 2 but counting from 0.

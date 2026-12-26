# fat-32-most-clusters

**Facts** (generated from the build log and the tally): a 136314891 KiB image.

FAT32 with 268435446 clusters, the most there are: the last one has the number of the bad mark. What a careless reader does with it: takes the last cluster for one outside the volume, numbering the clusters from 2 but counting from 0.

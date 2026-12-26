# fat-32-most-clusters-usable

**Facts** (generated from the build log and the tally): a 136314891 KiB image.

FAT32 with 268435445 clusters: the last one has the highest number below the bad mark, and a file ends in it. What a careless reader does with it: takes the last cluster for one outside the volume, numbering the clusters from 2 but counting from 0.

# fat-12-last-entries

**Facts** (generated from the build log and the tally): a 1723 KiB image.

A chain through the last three clusters of FAT12: the last entry lies in half a byte. What a careless reader does with it: takes the last cluster for one outside the volume, numbering the clusters from 2 but counting from 0.

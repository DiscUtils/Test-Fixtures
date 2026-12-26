# fat-16-65524-clusters-s64

**Facts** (generated from the build log and the tally): a 2147369472 bytes image.

FAT16 at its largest: 65524 clusters of 32 KiB. What a careless reader does with it: takes the last cluster for one outside the volume, numbering the clusters from 2 but counting from 0; reads the 16-bit number of sectors only.

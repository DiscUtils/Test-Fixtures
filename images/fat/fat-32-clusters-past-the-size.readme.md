# fat-32-clusters-past-the-size

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32: a file with clusters behind its size, as fallocate leaves them. What a careless reader does with it: takes the length of the chain for the size of a file.

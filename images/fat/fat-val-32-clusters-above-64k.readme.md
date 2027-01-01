# fat-val-32-clusters-above-64k

**Facts** (generated from the build log and the tally): a 48 MiB image.

Files and folders whose clusters lie above 65535: the high word of the first cluster counts. What a careless reader does with it: reads the low half of a FAT32 entry's first cluster; takes the low 16 bits of a FAT32 entry; reads the low half of a FAT32 entry's first cluster.

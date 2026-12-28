# fat-inv-root-001-b1

**Facts** (generated from the build log and the tally): a 40 MiB image.

The only cluster of the FAT32 root is linked to the first number behind the volume, where an old folder lies. It is full, so no end marker stops a reader there. What a careless reader does with it: reads whatever a cluster number leads to.

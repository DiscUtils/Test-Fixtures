# fat-12-last-entries

**Facts** (generated from the build log and the tally): a 1723 KiB image.

A chain through the last three clusters of a FAT12 of 3413 entries: the last one has no second entry beside it. What a careless reader does with it: takes the last cluster for one outside the volume, numbering the clusters from 2 but counting from 0; counts 341 FAT12 entries to a sector of 512 bytes, as if no entry lay across two sectors; decodes a FAT12 in groups of 3 bytes for two entries and drops the entry in the 2 bytes that are left.

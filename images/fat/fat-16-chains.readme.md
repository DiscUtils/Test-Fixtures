# fat-16-chains

**Facts** (generated from the build log and the tally): a 16 MiB image.

The values that a FAT entry can hold on FAT16: links forward and back, to the first and the last cluster, every end mark, a bad cluster. What a careless reader does with it: takes every file and folder as clusters in a row; takes the last cluster for one outside the volume, numbering the clusters from 2 but counting from 0; counts a cluster with the bad mark as free. The deleted `/cases/FAT-CHAIN-027/DEL.TXT` still has its first cluster 34 and its size 5000 behind the byte 0xE5, and the FAT entries 34 to 36 are free.

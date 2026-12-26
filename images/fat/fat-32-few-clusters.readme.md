# fat-32-few-clusters

**Facts** (generated from the build log and the tally): a 8 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-021: fat:layout.fat_bits=32 & fat:layout.clusters<=65524. The mistake it shows: takes the FAT type from the number of clusters alone (fat32-by-count: free 16043 for 16056). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

FAT32 by its fields with the clusters of a FAT16 volume. What a careless reader does with it: takes the FAT type from the number of clusters alone.

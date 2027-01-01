# exfat-grd-chain-015

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-GRD-CHAIN-015: directory entry 127 of the directory of path / EntryType@0 u8 0x05 FAT entry of cluster 5 in FAT 0 FatEntry[5]@0 u32le 0. The mistake it shows: Follows the root directory's chain through a free FAT entry (0) as if it were a cluster number, and its user sees the later entries f42 to f60 missing or read from the wrong place.

This does not hold here: In a FAT chain (NoFatChain clear, and the root), every entry followed holds a cluster index from 2 to ClusterCount+1 or a value of FFFFFFF7h or above. What a careless reader does with it: takes the invalid link as the end of the root and lists x and f01..f40 with no error, dropping the files of the second cluster.

# exfat-inv-chain-005-b1

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-CHAIN-005: directory entry 127 of the directory of path / EntryType@0 u8 0x05 FAT entry of cluster 5 in FAT 0 FatEntry[5]@0 u32le 0. The mistake it shows: Takes the invalid link as the end of the root and lists x and f01..f40 with no error, dropping the files of the second cluster. Right: refused, as Linux reads; a program that lists the good part and reports the damage does not make the mistake.

This does not hold here: In a FAT chain (NoFatChain clear, and the root), every entry followed holds a cluster index from 2 to ClusterCount+1 or a value of FFFFFFF7h or above. What a careless reader does with it: takes the invalid link as the end of the root and lists x and f01..f40 with no error, dropping the files of the second cluster.

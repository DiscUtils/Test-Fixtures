# exfat-grd-chain-013

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-GRD-CHAIN-013: directory entry 127 of the directory of path / EntryType@0 u8 0x05 FAT entry of cluster 5 in FAT 0 FatEntry[5]@0 u32le 5. The mistake it shows: Walks a directory's chain until an end mark; the looping cluster has no 00h, so it lists the entries again and again, hangs or runs out of memory.

This does not hold here: The FAT chain of a directory, the root included, never leads back to a cluster it has already passed. What a careless reader does with it: walks a directory's chain until an end mark; the looping cluster has no 00h, so it lists x and f01..f40 again and again, hangs or runs out of memory.

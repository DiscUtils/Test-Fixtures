# exfat-inv-chain-004-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-CHAIN-004: directory entry 127 of the directory of path / EntryType@0 u8 0x05 FAT entry of cluster 5 in FAT 0 FatEntry[5]@0 u32le 5. The mistake it shows: Walks a directory's chain until an end mark; the looping cluster has no 00h, so it lists x and f01..f40 again and again, hangs or runs out of memory. Right: as Linux reads (rules.md section 7), the mount is refused ('The cluster chain has a loop'). fsck.exfat cuts the root at cluster 5, so f42..f60 in cluster 7 are lost (f41 is already deleted by the break's own 05h). relan stops the root walk after ClusterCount clusters and fails (source, not run). A folder whose chain loops behind its DataLength lists whole in Linux, since the walk is bounded by DataLength and stops at the 00h entry (run).

This does not hold here: The FAT chain of a directory, the root included, never leads back to a cluster it has already passed. What a careless reader does with it: walks a directory's chain until an end mark; the looping cluster has no 00h, so it lists x and f01..f40 again and again, hangs or runs out of memory.

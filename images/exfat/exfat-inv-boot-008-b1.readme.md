# exfat-inv-boot-008-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-008: main boot sector (sector 0 of the main boot region) FatLength@84 u32le 2049 backup boot sector (sector 0 of the backup boot region) FatLength@84 u32le 2049 --sums main --sums backup. The mistake it shows: Does not test the end of the FAT against the start of the cluster heap and lists the files of a volume whose regions overlap. Right: refused: the FAT ends inside the cluster heap (3.1.6, 3.1.8).

This does not hold here: FatOffset is at least 24 and ClusterHeapOffset is at least FatOffset + FatLength * NumberOfFats. What a careless reader does with it: does not test the end of the FAT against the start of the cluster heap and lists the files of a volume whose regions overlap.

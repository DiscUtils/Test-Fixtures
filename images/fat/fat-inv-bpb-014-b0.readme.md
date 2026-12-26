# fat-inv-bpb-014-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-014: set bpb+fat_length16 0. The mistake it shows: takes a volume without root entries for FAT32, one with some for FAT12/16 (fat32-by-root-entries: a volume that is none, with 2 names in it).

FAT16 with a FAT size of 0: the serial number and the label stand where FAT32 has its own. What a careless reader does with it: takes a volume without root entries for FAT32, one with some for FAT12/16.

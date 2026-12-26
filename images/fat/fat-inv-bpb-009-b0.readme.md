# fat-inv-bpb-009-b0

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-009: set bkboot+fat_length32 0; set bpb+fat_length32 0. The mistake it shows: takes a volume without a FAT size, its data right behind the reserved sectors (fatlen-any: a volume that is none, with 1 names in it).

FAT32 with a FAT of 0 sectors. What a careless reader does with it: takes a volume without a FAT size, its data right behind the reserved sectors.

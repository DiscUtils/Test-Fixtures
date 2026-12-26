# fat-inv-bpb-006-b2

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-006: the FAT size (32 bits) of both boot sectors = 0x8000046A; cluster 1002 is a folder with one entry, OLDFILE.TXT, 500 bytes in cluster 1015. The mistake it shows: counts the first data sector in 32 bits, so a FAT size of 2^31 sectors and more wraps away (data-sector-32-bits: a volume that is none, with 1 names in it).

A FAT32 volume whose two boot sectors state a FAT size above 2^31 sectors, so the data area starts behind the volume; an old folder lies where a sum in 32 bits would arrive. What a careless reader does with it: counts the first data sector in 32 bits and shows a volume that is none.

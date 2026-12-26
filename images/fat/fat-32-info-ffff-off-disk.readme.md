# fat-32-info-ffff-off-disk

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-FSINFO-016: fat:bpb.info_sector=65535 & fat:info.missing. The mistake it shows: opens the volume and loses or changes one of the two files (README.TXT, 1500 bytes; A long name.txt, 700 bytes), for example takes it for FAT16 by its 32232 clusters and shows an empty root without an error; or crashes on the FSInfo sector past the end. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

FSInfo in sector 0xFFFF, none, on a disk that ends before that sector. A disk so small has 32232 clusters: by fatgen's count of clusters that is FAT16, by the 16-bit FAT size of 0, which mkfs.fat and Linux go by, FAT32. What a careless reader does with it: goes on without an FSInfo sector that cannot be read; takes FSInfo sector 0xFFFF as none.

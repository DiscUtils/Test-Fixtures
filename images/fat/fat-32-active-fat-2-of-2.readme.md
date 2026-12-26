# fat-32-active-fat-2-of-2

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-031: fat:bpb.mirror_off. The mistake it shows: uses the active FAT number of the FAT32 flags without checking it against BPB_NumFATs, so it takes data sectors after the last FAT for a FAT and gives wrong or missing contents without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The FAT32 flags name an active FAT that the volume does not have. What a careless reader does with it: reads the FAT copy that the FAT32 flags name.

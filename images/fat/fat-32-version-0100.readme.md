# fat-32-version-0100

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-032: fat:bpb.version>=1. The mistake it shows: does not check BPB_FSVer and mounts a FAT32 volume whose version is not 0.0, the only defined one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one. FAT-BPB-046: fat:bpb.version>=1. The mistake it shows: does not check BPB_FSVer, and mounts a FAT32 volume whose version is not the defined 0:0. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

FAT32 of version 1.0, which no writer makes. What a careless reader does with it: takes a FAT32 volume only with version 0.0.

# fat-inv-bpb-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-003: set bpb+reserved 0. The mistake it shows: takes 0 reserved sectors, and reads the first FAT from sector 0 (reserved-any: a volume that is none, with 0 names in it).

There are 0 reserved sectors: the FAT would begin with the boot sector. What a careless reader does with it: takes 0 reserved sectors, and reads the first FAT from sector 0.

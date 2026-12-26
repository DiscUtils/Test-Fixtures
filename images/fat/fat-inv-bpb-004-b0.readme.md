# fat-inv-bpb-004-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-004: set bpb+fats 0. The mistake it shows: takes any number of FATs, 0 too (fats-any: a volume that is none, with 2 names in it).

The volume says that it has no FAT. What a careless reader does with it: takes any number of FATs, 0 too.

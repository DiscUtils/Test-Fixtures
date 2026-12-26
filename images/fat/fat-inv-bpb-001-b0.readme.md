# fat-inv-bpb-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-001: set bpb+sector_size 1000. The mistake it shows: takes any sector size (sector-any: a volume that is none, with 0 names in it).

The sector size is 1000: no power of two. What a careless reader does with it: takes any sector size.

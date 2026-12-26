# fat-inv-bpb-001-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-001: set bpb+sector_size 0. The mistake it shows: takes any sector size (sector-any: stops: ZeroDivisionError).

The sector size is 0. What a careless reader does with it: takes any sector size.

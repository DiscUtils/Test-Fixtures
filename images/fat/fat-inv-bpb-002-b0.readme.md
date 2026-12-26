# fat-inv-bpb-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-002: set bpb+sec_per_clus 3. The mistake it shows: takes any number of sectors per cluster, 0 as 256 (cluster-any: a volume that is none, with 10 names in it).

A cluster has 3 sectors: no power of two. What a careless reader does with it: takes any number of sectors per cluster, 0 as 256.

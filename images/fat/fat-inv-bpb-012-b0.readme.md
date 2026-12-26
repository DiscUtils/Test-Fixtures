# fat-inv-bpb-012-b0

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-012: set bpb+root_cluster 0. The mistake it shows: shows an empty root without an error, although the files are on the volume, as Linux does. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The FAT32 root is cluster 0: a root that holds nothing. What a careless reader does with it: takes root cluster 0 as 2.

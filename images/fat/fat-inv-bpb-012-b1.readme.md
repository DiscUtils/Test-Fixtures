# fat-inv-bpb-012-b1

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-012: set bpb+root_cluster 1. The mistake it shows: reads whatever a cluster number leads to (cluster-number-unchecked: a volume that is none, with 0 names in it). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The FAT32 root is cluster 1, a number that no cluster has. What a careless reader does with it: reads whatever a cluster number leads to.

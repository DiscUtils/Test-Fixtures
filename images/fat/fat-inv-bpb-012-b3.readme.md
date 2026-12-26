# fat-inv-bpb-012-b3

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-012: entry cluster:1000+0 OLDFILE TXT 0x20 15 500; fill cluster:1000+32 32 0; set bpb+root_cluster 1000. The mistake it shows: ends a chain at a free cluster (free-link-is-end: a volume that is none, with 1 names in it). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The FAT32 root is a free cluster, where an old folder lies. What a careless reader does with it: ends a chain at a free cluster.

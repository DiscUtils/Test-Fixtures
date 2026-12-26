# fat-32-format-stopped

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-052: fat:table.entry0=0 & fat:info.empty & fat:backup.sector=6. The mistake it shows: takes a free cluster (FAT entry 0) for the end of a chain and returns the two files short, or guesses their next clusters, or shows an empty root, without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A format that stopped behind the boot sector: no FAT, no FSInfo, no backup. What a careless reader does with it: ends a chain at a free cluster.

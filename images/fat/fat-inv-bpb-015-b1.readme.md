# fat-inv-bpb-015-b1

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-015: set bpb+reserved 1. The mistake it shows: reads the first cluster of a folder only (no-chain-behind-first: a volume that is none, with 0 names in it). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

One reserved sector is left: FSInfo and the backup lie in what is now the FAT. What a careless reader does with it: reads the first cluster of a folder only.

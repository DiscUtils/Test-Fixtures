# fat-32-root-entries

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-043: fat:layout.fat_bits=32 & fat:bpb.root_entries=32. The mistake it shows: leaves the root entries of a FAT32 volume out of the layout (root-on-32-ignored: clusters 80628 for 80626). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

FAT32 whose boot sector names 32 root entries too: the data begins behind them. What a careless reader does with it: leaves the root entries of a FAT32 volume out of the layout.

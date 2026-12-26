# fat-inv-bpb-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-005: set bpb+root_entries 0. The mistake it shows: takes the root for 512 entries (root-512: clusters 8167 for 8175). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

FAT16 with 0 root entries: a root that holds nothing. What a careless reader does with it: takes the root for 512 entries; takes a volume without root entries for FAT32, one with some for FAT12/16.

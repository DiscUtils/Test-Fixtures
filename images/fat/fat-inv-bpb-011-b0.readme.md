# fat-inv-bpb-011-b0

**Facts** (generated from the build log and the tally): a 33034 KiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-011: set bpb+sectors32 66069; sectors 66069. The mistake it shows: takes the FAT type from the number of clusters alone (fat32-by-count: a volume that is none, with 8 names in it). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A volume with a 16-bit FAT size and 65525 clusters, one more than FAT16 can have. What a careless reader does with it: takes the FAT type from the number of clusters alone.

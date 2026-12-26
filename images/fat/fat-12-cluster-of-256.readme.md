# fat-12-cluster-of-256

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-056: fat:bpb.sec_per_clus=0. The mistake it shows: opens the volume but takes 0 as some other cluster size than 256 sectors (for example 1 or 128), and so returns wrong bytes for /BIG.BIN without an error; or crashes with a division by zero. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

No sectors per cluster, FreeDOS's way to say 256: two files lie in clusters of 128 KiB. What a careless reader does with it: takes any number of sectors per cluster, 0 as 256.

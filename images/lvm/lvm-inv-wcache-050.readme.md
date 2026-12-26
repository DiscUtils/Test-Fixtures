# lvm-inv-wcache-050

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes the entry for sector 12 as one for the block that sector 12 lies in: the bytes at 4096 come from the cache. The driver fails that read.

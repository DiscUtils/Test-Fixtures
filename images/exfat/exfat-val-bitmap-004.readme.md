# exfat-val-bitmap-004

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-VAL-BITMAP-004: exfat:bitmap.runs>1. The mistake it shows: Reads the bitmap as one run from FirstCluster and shows a wrong free count or refuses the volume. Right: read the chain (spec 7.1.3: FirstCluster is the first cluster of a FAT chain). Linux reads clusters 2..8, finds cluster 8's own bit clear and refuses the mount with 'failed to load alloc-bitmap' (seen on v7.3 for a moved bitmap cluster left free, runs/linux-*.jsonl 'PROBE scattered bitmap'); were cluster 8 reused by a file it would mount with a wrong free count. fsck.exfat reads contiguously too and exited 0 on the probe. FatFs refuses a fragmented bitmap.

The allocation bitmap's chain is not contiguous. What a careless reader does with it: reads the bitmap as one run from FirstCluster and shows a wrong free count or refuses the volume.

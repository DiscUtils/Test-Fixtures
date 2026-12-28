# btrfs-inv-chunk-003-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-003: device 3 byte 55050240 planted@0 from bytes at 0 of path /d/nested @0:65536 chunk of data sub_stripes@46 u16 1. The mistake it shows: Divides the stripes by the stored sub_stripes and takes four stripes of data for two: big has bytes of nested. Right: refused.

This does not hold here: A RAID10 chunk item not flagged REMAPPED has sub_stripes 2. What a careless reader does with it: Divides the stripes by the stored sub_stripes: the second 64 KiB of big come from the mirror of the first. Right: refused.

# btrfs-inv-chunk-002-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-002: device 1 byte 112328704 planted@0 from bytes at 0 of path /d/nested @0:65536 chunk of data type@24 u64 1. The mistake it shows: Maps the chunk on its first stripe alone: big has bytes of nested. Right: refused, a single chunk has one stripe.

This does not hold here: A chunk item not flagged REMAPPED has the stripe count of its profile: single 1, DUP 2, RAID1 2, RAID1C3 3, RAID1C4 4, at least 2 for RAID10, at least 2 for RAID5 and at least 3 for RAID6. What a careless reader does with it: Maps the chunk on its first stripe alone: from 64 KiB on big has bytes of other offsets. Right: refused, a single chunk has one stripe.

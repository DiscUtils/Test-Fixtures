# btrfs-inv-chunk-007-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-007: device 1 byte 112328704 planted@0 from bytes at 0 of path /d/nested @0:65536 chunk of data type@24 u64 0x19. The mistake it shows: Tests for RAID1 first and takes stripe 0 for a whole copy: big has bytes of nested. Right: refused, two profiles at once.

This does not hold here: A chunk item's type has at most one profile bit. What a careless reader does with it: Tests for RAID1 first and takes stripe 0 for a whole copy: from 64 KiB on big has bytes of other offsets. Right: refused, two profiles at once.

# btrfs-inv-chunk-008-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-008: device 1 byte 112328704 planted@0 from bytes at 0 of path /d/nested @0:65536 chunk of data num_stripes@44 u16 1. The mistake it shows: Trusts the count and reads every unit from the first stripe: big has bytes of nested. Right: refused, the item has two stripes.

This does not hold here: The item size of a chunk item with num_stripes above 0 is 48 + 32 * num_stripes bytes. What a careless reader does with it: Trusts the count and takes a third stripe from the bytes behind the item: every third unit is read from nowhere, the others from the wrong place. Right: refused.

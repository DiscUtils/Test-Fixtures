# partitions-apm-inv-apm-003-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-INV-APM-003: 1+4=ffffffff. The mistake it shows: A reader that loops or allocates by the count tries about 4 billion entries: it hangs, runs out of memory, or reads past the disk's end (block 131072 on).

This does not hold here: pmMapBlkCnt of the first entry is at least 1 and at most the block count of the map partition, which lies on the disk. What a careless reader does with it: a reader that loops or allocates by the count tries about 4 billion entries: it hangs, runs out of memory, or reads past the disk's end (block 131072 on).

Linux: refuses the map. The count is negative in the signed number that Linux reads it into: the answer of a strict reader. The right list was read from this disk by file.

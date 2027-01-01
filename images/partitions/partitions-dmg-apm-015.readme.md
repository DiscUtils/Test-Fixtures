# partitions-dmg-apm-015

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-DMG-APM-015: 2+4=00000002. The mistake it shows: A reader that takes the loop bound from each entry in turn returns only partitions 1 and 2. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: every map entry within the count holds the same pmMapBlkCnt as the first entry. What a careless reader does with it: a reader that takes the loop bound from each entry in turn returns only 1: LBA 1, 63 and 2: LBA 64, 16384.

The right list was read from this disk by Linux and by libblkid, grub, sleuthkit, disktype, file.

# partitions-grd-apm-017

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-GRD-APM-017: 0+2=0000. The mistake it shows: A reader that divides by the block size crashes; one that steps entries by it reads block 0 again and again. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: sbBlkSize of the driver descriptor record is a non-zero multiple of 512. What a careless reader does with it: a reader that divides by the block size crashes; one that steps entries by it reads block 0 again and again for entry 1, for as long as it looks for the signature.

Linux: refuses the map. Linux takes a block size that is a power of two only: the answer of a strict reader. The right list was read from this disk by sleuthkit, disktype, file.

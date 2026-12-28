# iso9660-inv-block-001-b3

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-INV-BLOCK-001: put primary descriptor 128 4 both16 4096 + put sector 36 0 2048 copy: the 2048 bytes of sector 19 (the folder SUB) of the base. The mistake it shows: Divides by zero, loops, or reads at wrong offsets and returns garbage instead of an error. No block number can be turned into a byte position with an invalid size, so strict and lenient readers both refuse; a reader that assumes 2048 is guessing, not reading the recorded values (ecma-119 7.2.2, 9.4.13). At 4096 the unchanged volume space size times the block size exceeds the image (ISO9660-INV-VD-008). Linux agrees: it refuses all four values (0 and 256 as below its mount block size, 1536 and 4096 as a bad zone size; -o block=512 does not change this). NetBSD accepts powers of two from DEV_BSIZE up to MAXBSIZE, so 4096; libarchive rejects all four (bsdtar then shows an empty archive with exi.

This does not hold here: The logical block size of the primary volume descriptor is a power of two from 512 (2^(n+9), n>=0) up to the logical sector size (2048).

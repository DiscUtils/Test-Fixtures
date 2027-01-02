# reiser3-dmg-super-016

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REISER3-DMG-SUPER-016: cut /cut.bin 1048576. The mistake it shows: A reader that does not compare the block count with the image reads behind its end; its user gets a crash or short files without an error, where files before the cut still read.

The image of a volume ends in the middle of the data of /cut.bin, short of the block count in the superblock. A reader that does not compare the block count with the image reads behind its end; its user gets a crash or short files without an error, where files before the cut still read.

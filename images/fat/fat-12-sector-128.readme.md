# fat-12-sector-128

**Facts** (generated from the build log and the tally): a 512512 bytes image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-041: fat:bpb.sector_size=256 | fat:bpb.sector_size=128. The mistake it shows: opens the volume but does not use the stored sector size of 128 (for example assumes 512), and so shows an empty folder, wrong names or wrong bytes without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A disk of 128 bytes per sector, as mformat -S 0 makes it: old DOS disks had them, Linux refuses it. What a careless reader does with it: takes any sector size.

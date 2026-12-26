# fat-16-sector-8192

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-054: fat:bpb.sector_size>=8192. The mistake it shows: opens the volume but does not use the stored sector size of 8192 (it assumes 512 or caps at 4096): the FAT and the root are looked for at the wrong place, and the root shows as empty instead of README.TXT and BIG.BIN, without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Sectors of 8192 bytes: mkfs.fat makes them, Linux refuses them. What a careless reader does with it: takes any sector size.

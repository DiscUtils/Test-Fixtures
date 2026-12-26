# fat-32-mlabel-over-fat

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-TABLE-029: fat:bpb.reserved=7 & fat:table.entry0=1096897106. The mistake it shows: follows the zero entries of FAT copy 0 and returns the files short, empty or with wrong bytes without an error, or shows an empty root without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The first FAT begins with a copy of FSInfo and of the sectors behind it, which mlabel wrote one sector too far. What a careless reader does with it: reads the last FAT copy.

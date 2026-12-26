# fat-32-root-marked-ff0

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-ROOT-018: fat:layout.fat_bits=32 & fat:table.reserved>=1. The mistake it shows: opens the volume and lists an empty root, only one of the two files, or extra names from following 0x0FFFFFF0 as a cluster number, without an error. Taking the value for an end of chain cannot be seen on this disk: the root's end entry is in its first cluster, so the listing is the same as the lenient one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The root's FAT entry holds 0x0FFFFFF0, FreeDOS's bad mark. What a careless reader does with it: takes 0x0FFFFFF0 for the end of a chain.

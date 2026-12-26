# fat-inv-root-001-b0

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-ROOT-001: fat 2 2. The mistake it shows: goes round for ever in a chain that comes back (loop-unchecked: does not come back). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The only cluster of the FAT32 root is linked to itself. It is full, so no end marker stops a reader there. What a careless reader does with it: goes round for ever in a chain that comes back.

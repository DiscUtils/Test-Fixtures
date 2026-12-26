# fat-inv-root-001-b1

**Facts** (generated from the build log and the tally): a 40 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-ROOT-001: sectors 81936; lines sector:81920 8192 outside the volume; fats max 1 0x0FFFFFFF; entry sector:81920+0 OLDFILE TXT 0x20 15 500; fill sector:81920+32 32 0; fat 2 max. The mistake it shows: reads whatever a cluster number leads to (cluster-number-unchecked: a volume that is none, with 15 names in it). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The only cluster of the FAT32 root is linked to the first number behind the volume, where an old folder lies. It is full, so no end marker stops a reader there. What a careless reader does with it: reads whatever a cluster number leads to.

# fat-inv-bpb-016-b0

**Facts** (generated from the build log and the tally): a 320 KiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-016: fill 11 17 0; sectors 800. The mistake it shows: takes a disk without a BPB of any size for the floppy whose size is the next below (dos1x-any-size: a volume that is none, with 0 names in it). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A disk of 400 KB without a BPB: no DOS 1 floppy has this size. What a careless reader does with it: takes a disk without a BPB of any size for the floppy whose size is the next below.

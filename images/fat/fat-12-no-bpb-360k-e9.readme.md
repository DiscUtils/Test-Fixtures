# fat-12-no-bpb-360k-e9

**Facts** (generated from the build log and the tally): a 360 KiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-BPB-025: fat:boot.no_bpb. The mistake it shows: opens the disk with a wrong layout (wrong FAT length, root size or cluster size for its first FAT byte and disk size), so that it lists wrong or missing objects or returns wrong bytes without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A DOS 1 floppy of 360 KB: no BPB, the layout follows from the size. What a careless reader does with it: refuses a disk without a BPB, whatever its size.
